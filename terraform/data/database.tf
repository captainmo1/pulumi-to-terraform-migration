# Database, adopted from the Pulumi data stack in the data wave (ADR-0003). Written to match what
# exists, including two Pulumi-isms: the auto-generated names, and the description Pulumi fills in
# when none is given ("Managed by Pulumi"). For subnet and parameter groups the description can't be
# changed in place: Terraform's own default would mean replacing them, and the database with them.

# No ingress blocks on purpose: the "app -> db" rule belongs to the compute layer (ADR-0003). Without
# ingress/egress blocks Terraform doesn't manage the group's rules, so it never reverts that rule.
resource "aws_security_group" "db" {
  name        = "db-32a0b66"
  description = "PostgreSQL; ingress is added by the compute stack"
  vpc_id      = data.terraform_remote_state.network.outputs.vpc_id
}

resource "aws_db_subnet_group" "main" {
  name        = "db-e0efc32"
  description = "Managed by Pulumi"
  subnet_ids  = data.terraform_remote_state.network.outputs.private_subnet_ids
}

resource "aws_db_parameter_group" "main" {
  name        = "db-173e4b7"
  description = "Managed by Pulumi"
  family      = "postgres17"

  # rds.force_ssl = 1 was also set in Pulumi, but 1 is the postgres17 default: AWS reports it as an
  # engine default, the import can't see it, and declaring it would be a needless modify call.
  # Enforcing TLS doesn't depend on it being listed here.

  parameter {
    name  = "log_min_duration_statement"
    value = "1000"
  }
}

resource "aws_db_instance" "main" {
  identifier = "dbafe69c3"

  engine         = "postgres"
  engine_version = "17.12"
  # A minor upgrade in a maintenance window would change engine_version under both tools.
  auto_minor_version_upgrade = false
  instance_class             = "db.t4g.micro"

  allocated_storage = 20
  storage_type      = "gp3"
  storage_encrypted = true

  multi_az            = false
  publicly_accessible = false

  db_name  = "writecounter"
  username = "writecounter"
  # No password here: it is set, and stays in Pulumi's encrypted config and in Secrets Manager.
  # ignore_changes below keeps the adoption a pure no-op without the value ever entering Terraform.
  # Step 16 replaces this with a write-only argument fed from an ephemeral read.

  db_subnet_group_name   = aws_db_subnet_group.main.name
  parameter_group_name   = aws_db_parameter_group.main.name
  vpc_security_group_ids = [aws_security_group.db.id]

  backup_retention_period = 1
  deletion_protection     = true

  # As in Pulumi. With deletion protection and prevent_destroy, it only matters for a deliberate
  # teardown.
  skip_final_snapshot = true

  lifecycle {
    prevent_destroy = true
    # Temporary, removed in step 16 (hardening):
    #   password          - not in Terraform until it becomes a write-only argument
    #   apply_immediately - state-only; the import leaves it empty, so the schema default would
    #                       show as an update and fail the migration gate
    ignore_changes = [password, apply_immediately]
  }
}

# The secret's container only. Its value (the secret version) is deliberately not adopted: importing
# it would copy the password into Terraform state (ADR-0003). Step 16 brings it under Terraform as a
# write-only argument.
resource "aws_secretsmanager_secret" "db_connection" {
  name        = "db-connection-5b0962e"
  description = "write-counter database connection details"

  lifecycle {
    prevent_destroy = true
    # Temporary, removed in step 16: state-only arguments the import leaves empty, so their schema
    # defaults would show as an update. (Pulumi had recovery_window_in_days = 0.)
    ignore_changes = [recovery_window_in_days, force_overwrite_replica_secret]
  }
}
