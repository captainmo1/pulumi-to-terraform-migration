# Security groups, adopted from the Pulumi compute stack (compute wave, ADR-0003). Inline rules, as
# Pulumi had them: declaring them here means Terraform manages exactly these rules.

resource "aws_security_group" "alb" {
  name        = "alb-d641fd6"
  description = "write-counter ALB: HTTP from the internet"
  vpc_id      = local.network.vpc_id

  ingress {
    protocol    = "tcp"
    from_port   = 80
    to_port     = 80
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    protocol    = "-1"
    from_port   = 0
    to_port     = 0
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "app" {
  name        = "app-b1f8cce"
  description = "write-counter instances: HTTP from the ALB only"
  vpc_id      = local.network.vpc_id

  ingress {
    protocol        = "tcp"
    from_port       = 80
    to_port         = 80
    security_groups = [aws_security_group.alb.id]
  }

  # Outbound: PostgreSQL, Secrets Manager, S3 and the AL2023 package repos (via the NAT gateway).
  egress {
    protocol    = "-1"
    from_port   = 0
    to_port     = 0
    cidr_blocks = ["0.0.0.0/0"]
  }
}

# The cross-stack rule: lives on the data layer's DB security group, owned here (ADR-0003), so
# dependencies keep pointing down (compute -> data) and the DB group never manages its own ingress.
resource "aws_vpc_security_group_ingress_rule" "app_to_db" {
  security_group_id            = local.data.db_security_group_id
  referenced_security_group_id = aws_security_group.app.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "PostgreSQL from write-counter instances"
}
