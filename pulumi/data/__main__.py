"""Legacy data layer: RDS PostgreSQL and a Secrets Manager secret with its connection details.

The app artifact bucket used to live here; Terraform owns it since the pilot wave (terraform/data).
"""

import pulumi
import pulumi_aws as aws
import pulumi_terraform as terraform

import protection
import release
import tagging

tagging.register()
protection.register()
release.register()  # after protection: it overrides protect for released resources

config = pulumi.Config()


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
private_subnet_ids = network["private_subnet_ids"]

DB_NAME = "writecounter"
DB_USER = "writecounter"

# --- Database ---------------------------------------------------------------------------------

# No ingress rules of its own: the compute stack attaches the "app -> db" rule (step 5). Without an
# `ingress` argument the provider doesn't manage ingress here, so that cross-stack rule isn't
# reverted.
db_sg = aws.ec2.SecurityGroup(
    "db",
    vpc_id=vpc_id,
    description="PostgreSQL; ingress is added by the compute stack",
)

subnet_group = aws.rds.SubnetGroup("db", subnet_ids=private_subnet_ids)

params = aws.rds.ParameterGroup(
    "db",
    family="postgres17",
    parameters=[
        aws.rds.ParameterGroupParameterArgs(name="rds.force_ssl", value="1"),
        aws.rds.ParameterGroupParameterArgs(name="log_min_duration_statement", value="1000"),
    ],
)

db = aws.rds.Instance(
    "db",
    engine="postgres",
    engine_version=config.require("engineVersion"),
    # A minor upgrade in a maintenance window would change engine_version under both tools
    # mid-migration.
    auto_minor_version_upgrade=False,
    instance_class=config.require("instanceClass"),
    allocated_storage=20,
    storage_type="gp3",
    storage_encrypted=True,
    multi_az=False,
    publicly_accessible=False,
    db_name=DB_NAME,
    username=DB_USER,
    password=config.require_secret("dbPassword"),
    db_subnet_group_name=subnet_group.name,
    parameter_group_name=params.name,
    vpc_security_group_ids=[db_sg.id],
    backup_retention_period=1,
    # On from step 6: the database must survive any mistake made during the migration, in either
    # tool. Destroying the layer now takes a deliberate extra step (turn this off first).
    deletion_protection=True,
    # A real production database would keep a final snapshot. Here it keeps the layer cheap to
    # tear down once deletion protection is deliberately turned off.
    skip_final_snapshot=True,
)

# --- Connection secret (read by the instances through their role) ------------------------------

secret = aws.secretsmanager.Secret(
    "db-connection",
    description="write-counter database connection details",
    # Lets `pulumi destroy` remove it immediately instead of scheduling deletion in 7-30 days.
    recovery_window_in_days=0,
)

aws.secretsmanager.SecretVersion(
    "db-connection",
    secret_id=secret.id,
    secret_string=pulumi.Output.json_dumps(
        {
            "engine": "postgres",
            "host": db.address,
            "port": db.port,
            "username": DB_USER,
            "password": config.require_secret("dbPassword"),
            "dbname": DB_NAME,
        }
    ),
)

# --- App artifact bucket: moved to terraform/data in the pilot wave (ADR-0003). ---------------

pulumi.export("db_instance_identifier", db.identifier)
pulumi.export("db_address", db.address)
pulumi.export("db_port", db.port)
pulumi.export("db_name", DB_NAME)
pulumi.export("db_security_group_id", db_sg.id)
pulumi.export("db_secret_arn", secret.arn)
