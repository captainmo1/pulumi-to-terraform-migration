# Same names as the Pulumi compute stack's outputs.

output "alb_dns_name" {
  value = aws_lb.web.dns_name
}

output "alb_arn" {
  value = aws_lb.web.arn
}

output "target_group_arn" {
  value = aws_lb_target_group.web.arn
}

output "asg_name" {
  value = aws_autoscaling_group.web.name
}

output "app_security_group_id" {
  value = aws_security_group.app.id
}

output "launch_template_id" {
  value = aws_launch_template.app.id
}
