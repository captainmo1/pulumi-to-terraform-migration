locals {
  # default_tags don't reach tag_specifications (or ASG tags), so the full set is spelled out.
  instance_tags = {
    Project     = "write-counter"
    Environment = "prod"
    Repository  = "pulumi-to-terraform-migration"
    Name        = "write-counter"
  }
}

resource "aws_launch_template" "app" {
  name          = "app-00c271a"
  image_id      = "ami-0f806607306c019ac" # AL2023 arm64, pinned (docs/versions.md)
  instance_type = "t4g.small"

  iam_instance_profile {
    arn = aws_iam_instance_profile.app.arn
  }

  vpc_security_group_ids = [aws_security_group.app.id]

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  # Must render byte for byte what Pulumi wrote, or AWS gets a new template version. The template
  # was derived from those exact bytes (sha256 checked when adopting).
  user_data = base64encode(templatefile("${path.module}/user-data.sh.tftpl", {
    region     = "eu-north-1"
    secret_arn = local.data.db_secret_arn
    bucket     = local.data.artifact_bucket
  }))

  dynamic "tag_specifications" {
    for_each = ["instance", "volume"]
    content {
      resource_type = tag_specifications.value
      tags          = local.instance_tags
    }
  }

  update_default_version = true

  lifecycle {
    # Temporary, removed in step 16: state-only; the import leaves it empty, and applying it would
    # make Terraform recompute the default version.
    ignore_changes = [update_default_version]
  }
}

resource "aws_autoscaling_group" "web" {
  name                      = "web-4771def"
  min_size                  = 2
  max_size                  = 4
  desired_capacity          = 2
  vpc_zone_identifier       = local.network.private_subnet_ids
  target_group_arns         = [aws_lb_target_group.web.arn]
  health_check_type         = "ELB"
  health_check_grace_period = 300

  launch_template {
    id      = aws_launch_template.app.id
    version = aws_launch_template.app.latest_version
  }

  lifecycle {
    # Temporary, removed in step 16: state-only arguments the import leaves empty, so their schema
    # defaults would show as an update and fail the migration gate.
    ignore_changes = [force_delete, force_delete_warm_pool, ignore_failed_scaling_activities, wait_for_capacity_timeout]
  }

  dynamic "tag" {
    for_each = { for k, v in local.instance_tags : k => v if k != "Name" }
    content {
      key                 = tag.key
      value               = tag.value
      propagate_at_launch = false
    }
  }
}
