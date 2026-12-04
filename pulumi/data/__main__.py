"""Legacy data layer: RDS PostgreSQL and a Secrets Manager secret with its connection details.

The app artifact bucket used to live here; Terraform owns it since the pilot wave (terraform/data).
"""

import pulumi
import pulumi_aws as aws

import protection
import release
import tagging

tagging.register()
protection.register()
release.register()  # after protection: it overrides protect for released resources

config = pulumi.Config()
network = pulumi.StackReference(config.require("networkStack"))
vpc_id = network.require_output("vpc_id")
private_subnet_ids = network.require_output("private_subnet_ids")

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

# --- App artifact bucket ---------------------------------------------------------------------
# Rollback rehearsal (pilot): imported back from AWS while Terraform still manages it. The `import`
# option makes `pulumi up` adopt the existing resources instead of creating them, and fails if the
# code doesn't match what exists. Hence the explicit name and no force_destroy (state-only, like the
# Terraform side of the pilot).
ARTIFACT_BUCKET = "artifacts-c44cadd"

artifacts = aws.s3.Bucket(
    "artifacts",
    bucket=ARTIFACT_BUCKET,
    opts=pulumi.ResourceOptions(import_=ARTIFACT_BUCKET),
)

aws.s3.BucketPublicAccessBlock(
    "artifacts",
    bucket=artifacts.id,
    block_public_acls=True,
    block_public_policy=True,
    ignore_public_acls=True,
    restrict_public_buckets=True,
    opts=pulumi.ResourceOptions(import_=ARTIFACT_BUCKET),
)
aws.s3.BucketVersioning(
    "artifacts",
    bucket=artifacts.id,
    versioning_configuration=aws.s3.BucketVersioningVersioningConfigurationArgs(status="Enabled"),
    opts=pulumi.ResourceOptions(import_=ARTIFACT_BUCKET),
)
aws.s3.BucketServerSideEncryptionConfiguration(
    "artifacts",
    bucket=artifacts.id,
    rules=[
        aws.s3.BucketServerSideEncryptionConfigurationRuleArgs(
            apply_server_side_encryption_by_default=aws.s3.BucketServerSideEncryptionConfigurationRuleApplyServerSideEncryptionByDefaultArgs(
                sse_algorithm="AES256"
            ),
        )
    ],
    opts=pulumi.ResourceOptions(import_=ARTIFACT_BUCKET),
)

pulumi.export("db_instance_identifier", db.identifier)
pulumi.export("db_address", db.address)
pulumi.export("db_port", db.port)
pulumi.export("db_name", DB_NAME)
pulumi.export("db_security_group_id", db_sg.id)
pulumi.export("db_secret_arn", secret.arn)
pulumi.export("artifact_bucket", artifacts.bucket)
pulumi.export("artifact_bucket_arn", artifacts.arn)
