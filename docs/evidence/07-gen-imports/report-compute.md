# Import report

Source: `compute.stack-export.json`

| | Count |
|---|---|
| Mapped (import blocks written) | 12 |
| Skipped | 5 |
| Other waves | 0 |
| **Unmapped** | **0** |
| **Errors** | **0** |

## Mapped

Physical names are the real, auto-generated ones from the export. The HCL must use them
literally (a `name_prefix` would force a replacement).

| Pulumi resource | Terraform address | Import ID | Physical names |
|---|---|---|---|
| `aws:iam/role:Role` `app` | `aws_iam_role.app` | `app-4298d58` | `outputs.name` = `app-4298d58` |
| `aws:iam/instanceProfile:InstanceProfile` `app` | `aws_iam_instance_profile.app` | `app-d13de98` | `outputs.name` = `app-d13de98` |
| `aws:iam/rolePolicyAttachment:RolePolicyAttachment` `app-ssm` | `aws_iam_role_policy_attachment.ssm` | `app-4298d58/arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore` | — |
| `aws:iam/rolePolicy:RolePolicy` `app` | `aws_iam_role_policy.app` | `app-4298d58:app-044440d` | `outputs.name` = `app-044440d` |
| `aws:lb/targetGroup:TargetGroup` `web` | `aws_lb_target_group.web` | `arn:aws:elasticloadbalancing:eu-north-1:${data.aws_caller_identity.current.account_id}:targetgroup/web-b78a423/49c51b168f85d698` | `outputs.name` = `web-b78a423` |
| `aws:ec2/securityGroup:SecurityGroup` `alb` | `aws_security_group.alb` | `sg-0ee774ea9bc97a86f` | `outputs.name` = `alb-d641fd6` |
| `aws:ec2/securityGroup:SecurityGroup` `app` | `aws_security_group.app` | `sg-0bfca8c54c1f72209` | `outputs.name` = `app-b1f8cce` |
| `aws:lb/loadBalancer:LoadBalancer` `web` | `aws_lb.web` | `arn:aws:elasticloadbalancing:eu-north-1:${data.aws_caller_identity.current.account_id}:loadbalancer/app/web-f74b0f6/51f8559e2fdce3e6` | `outputs.name` = `web-f74b0f6` |
| `aws:vpc/securityGroupIngressRule:SecurityGroupIngressRule` `app-to-db` | `aws_vpc_security_group_ingress_rule.app_to_db` | `sgr-03d75f375fa327c30` | — |
| `aws:ec2/launchTemplate:LaunchTemplate` `app` | `aws_launch_template.app` | `lt-0b6d74502060a5a29` | — |
| `aws:lb/listener:Listener` `http` | `aws_lb_listener.http` | `arn:aws:elasticloadbalancing:eu-north-1:${data.aws_caller_identity.current.account_id}:listener/app/web-f74b0f6/51f8559e2fdce3e6/e2b2ec3248ba7fb5` | — |
| `aws:autoscaling/group:Group` `web` | `aws_autoscaling_group.web` | `web-4771def` | `outputs.name` = `web-4771def` |

## Skipped

| Pulumi resource | Reason |
|---|---|
| `pulumi:pulumi:Stack` `compute-prod` | component (not an AWS resource) |
| `pulumi:providers:pulumi` `default` | Pulumi-internal object |
| `pulumi:providers:aws` `default_7_53_0` | Pulumi-internal object |
| `pulumi:pulumi:StackReference` `organization/data/prod` | Pulumi-internal object |
| `pulumi:pulumi:StackReference` `organization/network/prod` | Pulumi-internal object |
