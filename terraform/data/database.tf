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
  # Write-only: sent to AWS when password_wo_version changes, never stored in state or plan. The
  # value is the one already in the connection secret (see local.db_password), so this is not a
  # rotation: the app reads the secret only at startup. Rotating = new value + bump both versions
  # + an instance refresh.
  password_wo         = local.db_password
  password_wo_version = 1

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
  }
}

resource "aws_secretsmanager_secret" "db_connection" {
  name        = "db-connection-5b0962e"
  description = "write-counter database connection details"

  # Pulumi had 0 (delete immediately). A deleted secret can now be restored for 7 days.
  recovery_window_in_days = 7

  lifecycle {
    prevent_destroy = true
  }
}

# The secret's current value, read during plan and apply and never written to state or plan files.
# Pulumi's secret version was never imported: an import would have copied the password into state.
ephemeral "aws_secretsmanager_secret_version" "db_connection" {
  secret_id = aws_secretsmanager_secret.db_connection.id
}

locals {
  db_password = jsondecode(ephemeral.aws_secretsmanager_secret_version.db_connection.secret_string).password
}

# Terraform now writes the secret's value, write-only. Same shape and password as Pulumi's version;
# the connection details come from the database resource. Creating it adds a new AWSCURRENT
# version with the same content (Pulumi's becomes AWSPREVIOUS). Bump the version to rewrite it.
resource "aws_secretsmanager_secret_version" "db_connection" {
  secret_id = aws_secretsmanager_secret.db_connection.id
  secret_string_wo = jsonencode({
    engine   = "postgres"
    host     = aws_db_instance.main.address
    port     = aws_db_instance.main.port
    username = aws_db_instance.main.username
    password = local.db_password
    dbname   = aws_db_instance.main.db_name
  })
  secret_string_wo_version = 1
}
