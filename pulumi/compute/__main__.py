"""Legacy compute layer: an internet-facing ALB in front of an ASG of write-counter instances.

Also owns one resource that lives on another stack's object: the ingress rule on the data stack's
DB security group that lets the app reach PostgreSQL.
"""

import base64
import json

import pulumi
import pulumi_aws as aws
import pulumi_terraform as terraform

import tagging

tagging.register()

config = pulumi.Config()
data = pulumi.StackReference(config.require("dataStack"))

db_sg_id = data.require_output("db_security_group_id")
db_secret_arn = data.require_output("db_secret_arn")


def terraform_outputs(layer: str) -> pulumi.Output[dict]:
    """Outputs of a layer Terraform already owns, read from its state in S3."""
    state = config.require_object("terraformState")
    return terraform.state.get_s3_reference_output(
        bucket=state["bucket"],
        key=f"{layer}/terraform.tfstate",
        region=state["region"],
        profile=state["profile"],
    ).outputs


# Network wave: the network moved to terraform/network (same output names as before).
network = terraform_outputs("network")
vpc_id = network["vpc_id"]
public_subnet_ids = network["public_subnet_ids"]
private_subnet_ids = network["private_subnet_ids"]

# Pilot wave: the artifact bucket moved to terraform/data (same output names as before).
tf_data = terraform_outputs("data")
artifact_bucket = tf_data["artifact_bucket"]
artifact_bucket_arn = tf_data["artifact_bucket_arn"]
region = aws.config.region

ALL_TRAFFIC_OUT = aws.ec2.SecurityGroupEgressArgs(
    protocol="-1", from_port=0, to_port=0, cidr_blocks=["0.0.0.0/0"]
)

# --- Security groups --------------------------------------------------------------------------

alb_sg = aws.ec2.SecurityGroup(
    "alb",
    vpc_id=vpc_id,
    description="write-counter ALB: HTTP from the internet",
    ingress=[
        aws.ec2.SecurityGroupIngressArgs(
            protocol="tcp", from_port=80, to_port=80, cidr_blocks=["0.0.0.0/0"]
        )
    ],
    egress=[ALL_TRAFFIC_OUT],
)

app_sg = aws.ec2.SecurityGroup(
    "app",
    vpc_id=vpc_id,
    description="write-counter instances: HTTP from the ALB only",
    ingress=[
        aws.ec2.SecurityGroupIngressArgs(
            protocol="tcp", from_port=80, to_port=80, security_groups=[alb_sg.id]
        )
    ],
    # Outbound: PostgreSQL, Secrets Manager, S3 and the AL2023 package repos (via the NAT gateway).
    egress=[ALL_TRAFFIC_OUT],
)

# The cross-stack resource: owned by this stack, attached to the data stack's security group.
aws.vpc.SecurityGroupIngressRule(
    "app-to-db",
    security_group_id=db_sg_id,
    referenced_security_group_id=app_sg.id,
    ip_protocol="tcp",
    from_port=5432,
    to_port=5432,
    description="PostgreSQL from write-counter instances",
)

# --- Load balancer ----------------------------------------------------------------------------

alb = aws.lb.LoadBalancer(
    "web",
    load_balancer_type="application",
    security_groups=[alb_sg.id],
    subnets=public_subnet_ids,
)

target_group = aws.lb.TargetGroup(
    "web",
    port=80,
    protocol="HTTP",
    target_type="instance",
    vpc_id=vpc_id,
    deregistration_delay=30,
    # /livez, not /healthz: a database blip must not mark every instance unhealthy and make the
    # ASG replace them (instance IDs must survive the migration).
    health_check=aws.lb.TargetGroupHealthCheckArgs(
        path="/livez",
        interval=10,
        timeout=5,
        healthy_threshold=2,
        unhealthy_threshold=3,
        matcher="200",
    ),
)

aws.lb.Listener(
    "http",
    load_balancer_arn=alb.arn,
    port=80,
    protocol="HTTP",
    default_actions=[
        aws.lb.ListenerDefaultActionArgs(type="forward", target_group_arn=target_group.arn)
    ],
)

# --- Instance role ----------------------------------------------------------------------------

role = aws.iam.Role(
    "app",
    assume_role_policy=json.dumps(
        {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {"Service": "ec2.amazonaws.com"},
                    "Action": "sts:AssumeRole",
                }
            ],
        }
    ),
)

aws.iam.RolePolicy(
    "app",
    role=role.id,
    policy=pulumi.Output.all(db_secret_arn, artifact_bucket_arn).apply(
        lambda a: json.dumps(
            {
                "Version": "2012-10-17",
                "Statement": [
                    {
                        "Sid": "ReadDbSecret",
                        "Effect": "Allow",
                        "Action": "secretsmanager:GetSecretValue",
                        "Resource": a[0],
                    },
                    {
                        "Sid": "ReadAppArtifacts",
                        "Effect": "Allow",
                        "Action": "s3:GetObject",
                        "Resource": f"{a[1]}/app/*",
                    },
                ],
            }
        )
    ),
)

# Shell access through Session Manager instead of SSH keys and an open port 22.
aws.iam.RolePolicyAttachment(
    "app-ssm",
    role=role.name,
    policy_arn="arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore",
)

profile = aws.iam.InstanceProfile("app", role=role.name)

# --- Launch template + ASG --------------------------------------------------------------------

# Kept tiny on purpose: everything that changes per release lives in the tarball's install.sh.
# Small, stable user data is also easy to adopt byte for byte later.
USER_DATA = """#!/bin/bash
set -euo pipefail
cat > /etc/write-counter.env <<EOF
AWS_REGION={region}
DB_SECRET_ID={secret_arn}
EOF
mkdir -p /opt/release
# Retry: a brand-new instance profile can take a few seconds to become usable.
for i in $(seq 1 20); do
  aws s3 cp s3://{bucket}/app/write-counter.tar.gz /opt/release/app.tar.gz && break
  sleep 6
done
tar -xzf /opt/release/app.tar.gz -C /opt/release
bash /opt/release/write-counter/deploy/install.sh
"""

user_data = pulumi.Output.all(region, db_secret_arn, artifact_bucket).apply(
    lambda a: base64.b64encode(
        USER_DATA.format(region=a[0], secret_arn=a[1], bucket=a[2]).encode()
    ).decode()
)

instance_tags = {**tagging.TAGS, "Name": "write-counter"}

launch_template = aws.ec2.LaunchTemplate(
    "app",
    image_id=config.require("amiId"),
    instance_type=config.require("instanceType"),
    iam_instance_profile=aws.ec2.LaunchTemplateIamInstanceProfileArgs(arn=profile.arn),
    vpc_security_group_ids=[app_sg.id],
    metadata_options=aws.ec2.LaunchTemplateMetadataOptionsArgs(
        http_endpoint="enabled", http_tokens="required", http_put_response_hop_limit=1
    ),
    user_data=user_data,
    tag_specifications=[
        aws.ec2.LaunchTemplateTagSpecificationArgs(resource_type=t, tags=instance_tags)
        for t in ("instance", "volume")
    ],
    update_default_version=True,
)

desired = int(config.require("desiredCapacity"))
asg = aws.autoscaling.Group(
    "web",
    min_size=desired,
    max_size=desired * 2,
    desired_capacity=desired,
    vpc_zone_identifiers=private_subnet_ids,
    target_group_arns=[target_group.arn],
    health_check_type="ELB",
    health_check_grace_period=300,
    launch_template=aws.autoscaling.GroupLaunchTemplateArgs(
        id=launch_template.id, version=launch_template.latest_version.apply(str)
    ),
    # Wait until the instances pass the target group health check, so `pulumi up` only succeeds
    # when the app actually serves traffic.
    wait_for_elb_capacity=desired,
    tags=[
        aws.autoscaling.GroupTagArgs(key=k, value=v, propagate_at_launch=False)
        for k, v in tagging.TAGS.items()
    ],
)

pulumi.export("alb_dns_name", alb.dns_name)
pulumi.export("alb_arn", alb.arn)
pulumi.export("target_group_arn", target_group.arn)
pulumi.export("asg_name", asg.name)
pulumi.export("app_security_group_id", app_sg.id)
pulumi.export("launch_template_id", launch_template.id)
