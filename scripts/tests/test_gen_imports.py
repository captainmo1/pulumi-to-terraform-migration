"""Tests for gen_imports.py against sanitized fixtures cut from the real stack exports.

The fixtures keep Pulumi's real export structure (format version 3, URNs with parent types, the
secret signature) with the account ID replaced and secret ciphertext removed.
"""

import copy
import json
import re
from pathlib import Path

import gen_imports as gi
import pytest

HERE = Path(__file__).parent
FIXTURES = HERE / "fixtures"
MAPPING = HERE.parent / "import-mapping.yaml"


def run(tmp_path, *args, export="data"):
    imports, report = tmp_path / "imports.tf", tmp_path / "report.md"
    code = gi.main(
        [
            "--export",
            str(FIXTURES / f"{export}.json") if isinstance(export, str) else str(export),
            "--mapping",
            str(MAPPING),
            "--imports-out",
            str(imports),
            "--report-out",
            str(report),
            *args,
        ]
    )
    return (
        code,
        imports.read_text() if imports.exists() else None,
        report.read_text() if report.exists() else "",
    )


def blocks(hcl: str) -> dict[str, str]:
    """{address: import id} from generated HCL."""
    return dict(re.findall(r'to = (\S+)\n  id = "([^"]+)"', hcl))


def write_export(tmp_path, resources, version=3):
    path = tmp_path / "export.json"
    path.write_text(json.dumps({"version": version, "deployment": {"resources": resources}}))
    return path


def fixture_resources(name):
    return json.loads((FIXTURES / f"{name}.json").read_text())["deployment"]["resources"]


# --- the real mapping against all three stacks ------------------------------------------------


def test_network_uses_terraform_import_ids_not_pulumi_ids(tmp_path):
    code, hcl, _ = run(tmp_path, export="network")
    assert code == 0
    got = blocks(hcl)
    # Pulumi stores rtbassoc-... and r-rtb-...<hash>; Terraform needs these composite forms.
    assert re.fullmatch(r"subnet-\w+/rtb-\w+", got['aws_route_table_association.private["1"]'])
    assert re.fullmatch(r"rtb-\w+_0\.0\.0\.0/0", got['aws_route.private_default["1"]'])
    assert got["aws_vpc.main"].startswith("vpc-")
    assert got["aws_nat_gateway.main"].startswith("nat-")
    assert got["aws_eip.nat"].startswith("eipalloc-")


def test_rds_imports_by_identifier_not_dbi_resource_id(tmp_path):
    code, hcl, _ = run(tmp_path)
    rds = next(r for r in fixture_resources("data") if r["type"] == "aws:rds/instance:Instance")
    assert rds["id"].startswith("db-")  # Pulumi's ID: the DbiResourceId
    assert code == 0
    assert blocks(hcl)["aws_db_instance.main"] == rds["outputs"]["identifier"]


def test_compute_maps_every_resource(tmp_path):
    code, hcl, report = run(tmp_path, export="compute")
    assert code == 0
    got = blocks(hcl)
    assert got["aws_iam_role_policy.app"].count(":") == 1  # role:policy
    assert got["aws_iam_role_policy_attachment.ssm"].endswith(
        "/arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
    )
    assert got["aws_vpc_security_group_ingress_rule.app_to_db"].startswith("sgr-")
    assert "**Unmapped** | **0**" in report


def test_internal_objects_components_and_the_secret_version_are_skipped(tmp_path):
    code, hcl, report = run(tmp_path)
    assert code == 0
    skipped = report.split("## Skipped")[1]
    for kind in ("pulumi:pulumi:Stack", "pulumi:providers:aws", "pulumi:pulumi:StackReference"):
        assert kind in skipped
    assert "aws:secretsmanager/secretVersion:SecretVersion" in skipped
    assert "secret value into Terraform state" in skipped
    assert "aws_secretsmanager_secret_version" not in hcl

    code, _, report = run(tmp_path, export="network")
    assert "`awsx:ec2:Vpc` `main` | component" in report


def test_report_lists_the_real_auto_generated_names(tmp_path):
    _, _, report = run(tmp_path)
    bucket = next(r for r in fixture_resources("data") if r["type"] == "aws:s3/bucket:Bucket")
    assert f"`outputs.bucket` = `{bucket['outputs']['bucket']}`" in report


# --- filters ---------------------------------------------------------------------------------


def test_wave_filter_selects_only_the_pilot_bucket(tmp_path):
    code, hcl, report = run(tmp_path, "--wave", "pilot")
    assert code == 0
    assert sorted(blocks(hcl)) == [
        "aws_s3_bucket.artifacts",
        "aws_s3_bucket_public_access_block.artifacts",
        "aws_s3_bucket_server_side_encryption_configuration.artifacts",
        "aws_s3_bucket_versioning.artifacts",
    ]
    assert "## Other waves" in report and "aws:rds/instance:Instance" in report


def test_stack_filter(tmp_path):
    code, hcl, _ = run(tmp_path, "--stack", "network", export="data")
    assert code == 0 and blocks(hcl) == {}
    code, hcl, _ = run(tmp_path, "--stack", "prod/data", export="data")
    assert code == 0 and "aws_db_instance.main" in blocks(hcl)


def test_account_expr_keeps_the_account_id_out_of_code(tmp_path):
    code, hcl, _ = run(
        tmp_path, "--account-expr", "data.aws_caller_identity.current.account_id", export="compute"
    )
    assert code == 0
    assert "123456789012" not in hcl
    assert ":${data.aws_caller_identity.current.account_id}:loadbalancer/" in hcl


# --- failing loudly --------------------------------------------------------------------------


def test_unmapped_resource_fails_and_writes_nothing(tmp_path, capsys):
    res = fixture_resources("data")
    extra = copy.deepcopy(next(r for r in res if r["type"] == "aws:s3/bucket:Bucket"))
    extra["type"] = "aws:sqs/queue:Queue"
    extra["urn"] = extra["urn"].replace("aws:s3/bucket:Bucket", "aws:sqs/queue:Queue")
    code, hcl, report = run(tmp_path, export=write_export(tmp_path, [*res, extra]))
    assert code == 1
    assert hcl is None
    assert "aws:sqs/queue:Queue" in capsys.readouterr().err
    assert "## Unmapped" in report


def test_refuses_to_put_a_secret_into_an_import_id(tmp_path):
    res = fixture_resources("data")
    mapping = tmp_path / "m.yaml"
    mapping.write_text(
        "version: 1\nskip_types: ['pulumi:*']\nresources:\n"
        "  - {pulumi_type: 'aws:rds/instance:Instance', name: db, terraform_type: aws_db_instance,"
        " address: aws_db_instance.main, import_id: '{outputs.password}'}\n"
    )
    result = gi.plan(
        [gi.Resource.from_export(r) for r in res if r["type"] == "aws:rds/instance:Instance"],
        *gi.load_mapping(mapping),
    )
    assert result.mapped == []
    assert "is a Pulumi secret" in result.errors[0]


def test_missing_template_field_is_an_error(tmp_path):
    res = [gi.Resource.from_export(r) for r in fixture_resources("data")]
    rule = gi.Rule(
        pulumi_type="aws:s3/bucket:Bucket",
        terraform_type="aws_s3_bucket",
        address="aws_s3_bucket.x",
        import_id="{outputs.doesNotExist}",
    )
    result = gi.plan([r for r in res if r.type == rule.pulumi_type], [], [rule])
    assert "not found" in result.errors[0]


def test_duplicate_terraform_address_is_an_error():
    res = [gi.Resource.from_export(r) for r in fixture_resources("network")]
    subnets = [r for r in res if r.type == "aws:ec2/subnet:Subnet"]
    rule = gi.Rule(
        pulumi_type="aws:ec2/subnet:Subnet", terraform_type="aws_subnet", address="aws_subnet.same"
    )
    result = gi.plan(subnets, [], [rule])
    assert len(result.mapped) == 1
    assert "already used" in result.errors[0]


def test_unsupported_export_version_is_rejected(tmp_path):
    code, _, _ = run(tmp_path, export=write_export(tmp_path, [], version=2))
    assert code == 2


def test_mapping_rejects_an_address_of_the_wrong_type(tmp_path):
    mapping = tmp_path / "m.yaml"
    mapping.write_text(
        "version: 1\nresources:\n"
        "  - {pulumi_type: 'aws:s3/bucket:Bucket', terraform_type: aws_s3_bucket,"
        " address: aws_s3_object.x}\n"
    )
    with pytest.raises(gi.MappingError, match=r"must start with aws_s3_bucket\."):
        gi.load_mapping(mapping)


def test_fixtures_are_sanitized():
    for path in FIXTURES.glob("*.json"):
        text = path.read_text()
        accounts = set(re.findall(r"(?<!\d)\d{12}(?!\d)", text))
        assert accounts <= {"123456789012"}, path
        for m in re.finditer(r'"ciphertext": "([^"]*)"', text):
            assert m.group(1) == "v1:REDACTED-FOR-FIXTURE", path
