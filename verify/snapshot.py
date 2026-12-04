#!/usr/bin/env python3
"""Snapshot the identity of every resource, and diff two snapshots (definition of done #6).

    verify/snapshot.py take <out.json> --base-url http://<alb> [--exclude-run <run_id>]
    verify/snapshot.py diff <before.json> <after.json>

`take` records, for all three layers, what proves a resource was not recreated: its ID, its creation
timestamp where AWS has one, and IDs AWS assigns once per creation (RDS DbiResourceId, IAM RoleId,
instance profile ID). The VPC has no creation time in EC2, so it comes from CloudTrail when the
event is still within CloudTrail's 90-day lookup window. It also records the data checksum through
the app: over all rows, and (with --exclude-run) over all rows except the run k6 is writing.

`diff` fails (exit 1) if any resource appeared, disappeared or changed identity, or if the rows
that existed before (the "after" checksum excluding the wave's run) don't hash to the "before"
checksum. Read-only: AWS CLI describe/list/get calls and app GETs. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import urllib.parse
import urllib.request
from datetime import UTC, datetime

TAG = ("Project", "write-counter")


def aws(*args: str) -> dict:
    # A fixed `aws` command with arguments built in this file: no untrusted input.
    out = subprocess.run(  # noqa: S603
        ["aws", *args, "--output", "json"],  # noqa: S607 (the AWS CLI from PATH, like the shell scripts)
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(out.stdout or "{}")


def tag_filter() -> list[str]:
    return ["--filters", f"Name=tag:{TAG[0]},Values={TAG[1]}"]


def vpc_created(vpc_id: str) -> str | None:
    events = aws(
        "cloudtrail", "lookup-events",
        "--lookup-attributes", f"AttributeKey=ResourceName,AttributeValue={vpc_id}",
        "--query", "Events[?EventName=='CreateVpc'].EventTime",
    )  # fmt: skip
    return events[0] if events else None


def network() -> dict:
    res: dict[str, dict] = {}
    vpcs = aws("ec2", "describe-vpcs", *tag_filter())["Vpcs"]
    if len(vpcs) != 1:
        raise SystemExit(f"expected exactly one tagged VPC, found {len(vpcs)}")
    vpc = vpcs[0]
    vpc_id = vpc["VpcId"]
    res["vpc"] = {"id": vpc_id, "cidr": vpc["CidrBlock"], "created": vpc_created(vpc_id)}
    in_vpc = ["--filters", f"Name=vpc-id,Values={vpc_id}"]
    for s in aws("ec2", "describe-subnets", *in_vpc)["Subnets"]:
        res[f"subnet/{s['SubnetId']}"] = {"az": s["AvailabilityZone"], "cidr": s["CidrBlock"]}
    for rt in aws("ec2", "describe-route-tables", *in_vpc)["RouteTables"]:
        res[f"route-table/{rt['RouteTableId']}"] = {
            "associations": sorted(
                a.get("SubnetId", "main") for a in rt.get("Associations", []) if "SubnetId" in a
            ),
            "routes": sorted(
                f"{r.get('DestinationCidrBlock')}->{r.get('GatewayId') or r.get('NatGatewayId')}"
                for r in rt.get("Routes", [])
            ),
        }
    for igw in aws(
        "ec2", "describe-internet-gateways", "--filters", f"Name=attachment.vpc-id,Values={vpc_id}"
    )["InternetGateways"]:
        res[f"internet-gateway/{igw['InternetGatewayId']}"] = {}
    for nat in aws("ec2", "describe-nat-gateways", "--filter", f"Name=vpc-id,Values={vpc_id}")[
        "NatGateways"
    ]:
        if nat["State"] in ("deleted", "deleting"):
            continue
        res[f"nat-gateway/{nat['NatGatewayId']}"] = {
            "created": nat["CreateTime"],
            "eip": [a.get("AllocationId") for a in nat.get("NatGatewayAddresses", [])],
        }
    for sg in aws("ec2", "describe-security-groups", *in_vpc)["SecurityGroups"]:
        if sg["GroupName"] != "default":
            res[f"security-group/{sg['GroupId']}"] = {"name": sg["GroupName"]}
    return res


def data() -> dict:
    res: dict[str, dict] = {}
    for db in aws("rds", "describe-db-instances")["DBInstances"]:
        if {"Key": TAG[0], "Value": TAG[1]} not in db.get("TagList", []):
            continue
        res[f"rds/{db['DBInstanceIdentifier']}"] = {
            "resource_id": db["DbiResourceId"],
            "created": db["InstanceCreateTime"],
            "engine_version": db["EngineVersion"],
            "subnet_group": db["DBSubnetGroup"]["DBSubnetGroupName"],
            "parameter_groups": sorted(p["DBParameterGroupName"] for p in db["DBParameterGroups"]),
        }
    secrets = aws("secretsmanager", "list-secrets", "--filters", f"Key=tag-value,Values={TAG[1]}")[
        "SecretList"
    ]
    for s in secrets:
        res[f"secret/{s['Name']}"] = {"arn": s["ARN"], "created": s["CreatedDate"]}
    for b in aws("s3api", "list-buckets")["Buckets"]:
        if b["Name"].startswith("artifacts-"):
            res[f"bucket/{b['Name']}"] = {"created": b["CreationDate"]}
    return res


def compute(base_url: str) -> dict:
    res: dict[str, dict] = {}
    host = urllib.parse.urlparse(base_url).hostname
    lbs = [
        lb
        for lb in aws("elbv2", "describe-load-balancers")["LoadBalancers"]
        if lb["DNSName"] == host
    ]
    if len(lbs) != 1:
        raise SystemExit(f"no load balancer with DNS name {host}")
    lb = lbs[0]
    res[f"load-balancer/{lb['LoadBalancerName']}"] = {
        "arn": lb["LoadBalancerArn"],
        "created": lb["CreatedTime"],
    }
    for tg in aws("elbv2", "describe-target-groups", "--load-balancer-arn", lb["LoadBalancerArn"])[
        "TargetGroups"
    ]:
        res[f"target-group/{tg['TargetGroupName']}"] = {"arn": tg["TargetGroupArn"]}
    for li in aws("elbv2", "describe-listeners", "--load-balancer-arn", lb["LoadBalancerArn"])[
        "Listeners"
    ]:
        res[f"listener/{li['Port']}"] = {"arn": li["ListenerArn"]}

    asgs = aws("autoscaling", "describe-auto-scaling-groups", *tag_filter())["AutoScalingGroups"]
    for asg in asgs:
        lt = asg.get("LaunchTemplate", {})
        instance_ids = sorted(i["InstanceId"] for i in asg["Instances"])
        res[f"asg/{asg['AutoScalingGroupName']}"] = {
            "created": asg["CreatedTime"],
            "launch_template": f"{lt.get('LaunchTemplateId')}:{lt.get('Version')}",
            "desired": asg["DesiredCapacity"],
        }
        if instance_ids:
            reservations = aws("ec2", "describe-instances", "--instance-ids", *instance_ids)
            for r in reservations["Reservations"]:
                for i in r["Instances"]:
                    res[f"instance/{i['InstanceId']}"] = {
                        "launched": i["LaunchTime"],
                        "az": i["Placement"]["AvailabilityZone"],
                    }
        if lt.get("LaunchTemplateId"):
            t = aws(
                "ec2", "describe-launch-templates", "--launch-template-ids", lt["LaunchTemplateId"]
            )
            t = t["LaunchTemplates"][0]
            res[f"launch-template/{t['LaunchTemplateId']}"] = {
                "created": t["CreateTime"],
                "latest_version": t["LatestVersionNumber"],
                "default_version": t["DefaultVersionNumber"],
            }
            v = aws(
                "ec2", "describe-launch-template-versions",
                "--launch-template-id", t["LaunchTemplateId"], "--versions", "$Default",
            )["LaunchTemplateVersions"][0]  # fmt: skip
            profile_arn = v["LaunchTemplateData"].get("IamInstanceProfile", {}).get("Arn", "")
            if profile_arn:
                p = aws("iam", "get-instance-profile", "--instance-profile-name",
                        profile_arn.rsplit("/", 1)[-1])["InstanceProfile"]  # fmt: skip
                res[f"instance-profile/{p['InstanceProfileName']}"] = {
                    "id": p["InstanceProfileId"],
                    "created": p["CreateDate"],
                }
                for role in p["Roles"]:
                    res[f"iam-role/{role['RoleName']}"] = {
                        "id": role["RoleId"],
                        "created": role["CreateDate"],
                    }
    return res


def checksum(base_url: str, exclude_run: str | None = None) -> dict:
    url = f"{base_url.rstrip('/')}/api/checksum"
    if exclude_run:
        url += "?" + urllib.parse.urlencode({"exclude_run": exclude_run})
    with urllib.request.urlopen(url, timeout=30) as r:  # noqa: S310 (http to our own ALB)
        body = json.load(r)
    return {"rows": body["rows"], "checksum": body["checksum"]}


def take(args: argparse.Namespace) -> int:
    snap = {
        "taken_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "base_url": args.base_url,
        "resources": {
            **{f"network/{k}": v for k, v in network().items()},
            **{f"data/{k}": v for k, v in data().items()},
            **{f"compute/{k}": v for k, v in compute(args.base_url).items()},
        },
        "data": {"all": checksum(args.base_url)},
    }
    if args.exclude_run:
        snap["data"]["excluding_run"] = {
            "run_id": args.exclude_run,
            **checksum(args.base_url, args.exclude_run),
        }
    with open(args.out, "w") as f:
        json.dump(snap, f, indent=2, sort_keys=True, default=str)
        f.write("\n")
    print(f"{args.out}: {len(snap['resources'])} resources, {snap['data']['all']['rows']} rows")
    return 0


def diff(args: argparse.Namespace) -> int:
    before, after = (json.load(open(p)) for p in (args.before, args.after))  # noqa: SIM115
    b, a = before["resources"], after["resources"]
    problems = []
    for key in sorted(b.keys() - a.keys()):
        problems.append(f"gone:     {key}")
    for key in sorted(a.keys() - b.keys()):
        problems.append(f"new:      {key}")
    for key in sorted(a.keys() & b.keys()):
        if a[key] != b[key]:
            changed = {
                k: (b[key].get(k), a[key].get(k))
                for k in a[key] | b[key]
                if a[key].get(k) != b[key].get(k)
            }
            problems.append(f"changed:  {key} {changed}")

    old = before["data"]["all"]
    new = after["data"].get("excluding_run") or after["data"]["all"]
    data_ok = (old["rows"], old["checksum"]) == (new["rows"], new["checksum"])
    if not data_ok:
        problems.append(f"data:     rows/checksum before {old} vs after {new}")

    print(f"before: {before['taken_at']}  after: {after['taken_at']}")
    print(f"resources compared: {len(b.keys() & a.keys())}")
    excl = after["data"].get("excluding_run", {}).get("run_id")
    print(
        f"pre-existing rows: {old['rows']} -> {new['rows']}, checksum "
        f"{'unchanged' if data_ok else 'CHANGED'}" + (f" (excluding run {excl})" if excl else "")
    )
    for p in problems:
        print(p)
    print("RESULT: " + ("identical" if not problems else f"{len(problems)} difference(s)"))
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("take")
    t.add_argument("out")
    t.add_argument("--base-url", required=True)
    t.add_argument("--exclude-run")
    d = sub.add_parser("diff")
    d.add_argument("before")
    d.add_argument("after")
    args = p.parse_args(argv)
    return take(args) if args.cmd == "take" else diff(args)


if __name__ == "__main__":
    sys.exit(main())
