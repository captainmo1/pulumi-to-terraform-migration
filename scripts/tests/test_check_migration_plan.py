"""Tests for the migration gate, on plan JSON in Terraform's documented format."""

import json

import check_migration_plan as gate


def rc(address, actions, importing=False):
    change = {"actions": actions}
    if importing:
        change["importing"] = {"id": "some-id"}
    return {"address": address, "change": change}


def test_imports_noops_and_reads_pass():
    plan = {
        "resource_changes": [
            rc("aws_s3_bucket.artifacts", ["no-op"], importing=True),
            rc("aws_s3_bucket_versioning.artifacts", ["no-op"], importing=True),
            rc("aws_kms_key.state", ["no-op"]),
            rc("data.aws_iam_policy_document.x", ["read"]),
        ]
    }
    counts, offenders = gate.check(plan)
    assert offenders == []
    assert counts == {"import": 2, "no-op": 1, "read": 1}


def test_import_that_also_updates_fails():
    # e.g. force_destroy: state-only, but still an "update" in the plan (ADR-0003, known traps)
    plan = {"resource_changes": [rc("aws_s3_bucket.artifacts", ["update"], importing=True)]}
    _, offenders = gate.check(plan)
    assert offenders == ["aws_s3_bucket.artifacts: update (while importing)"]


def test_creates_deletes_and_replaces_fail():
    plan = {
        "resource_changes": [
            rc('aws_subnet.private["1"]', ["create"]),
            rc("aws_db_instance.main", ["delete", "create"]),
            rc("aws_eip.nat", ["delete"]),
        ]
    }
    _, offenders = gate.check(plan)
    assert len(offenders) == 3
    assert "aws_db_instance.main: delete+create" in offenders


def test_empty_plan_passes(tmp_path):
    path = tmp_path / "plan.json"
    path.write_text(json.dumps({"format_version": "1.2"}))
    assert gate.main([str(path)]) == 0


def test_cli_exit_codes_and_markdown(tmp_path, capsys):
    path = tmp_path / "plan.json"
    path.write_text(json.dumps({"resource_changes": [rc("aws_vpc.main", ["create"])]}))
    md = tmp_path / "gate.md"
    assert gate.main([str(path), "--markdown", str(md)]) == 1
    assert "**failed**" in md.read_text()
    assert "`aws_vpc.main: create`" in capsys.readouterr().out
    assert gate.main([str(tmp_path / "missing.json")]) == 2
