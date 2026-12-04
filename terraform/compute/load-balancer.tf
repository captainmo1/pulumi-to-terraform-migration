resource "aws_lb" "web" {
  name               = "web-f74b0f6"
  load_balancer_type = "application"
  internal           = false
  security_groups    = [aws_security_group.alb.id]
  subnets            = local.network.public_subnet_ids
}

resource "aws_lb_target_group" "web" {
  name                 = "web-b78a423"
  port                 = 80
  protocol             = "HTTP"
  target_type          = "instance"
  vpc_id               = local.network.vpc_id
  deregistration_delay = 30

  # /livez, not /healthz: a database blip must not mark every instance unhealthy and make the ASG
  # replace them.
  health_check {
    path                = "/livez"
    interval            = 10
    timeout             = 5
    healthy_threshold   = 2
    unhealthy_threshold = 3
    matcher             = "200"
  }
}

resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.web.arn
  port              = 80
  protocol          = "HTTP"

  # Written the way AWS reports a single-target forward (and the import stores it): a forward block
  # with one target group (weight 1). The target_group_arn shorthand alone would plan to remove this
  # block, i.e. a real ModifyListener call. AWS also reports stickiness "disabled, duration 0"; the
  # provider rejects duration 0 in config, and leaving the block out matches it.
  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.web.arn

    forward {
      target_group {
        arn    = aws_lb_target_group.web.arn
        weight = 1
      }
    }
  }
}
