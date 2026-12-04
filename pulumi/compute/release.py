"""Wave release for the compute stack (ADR-0003, ADR-0005): Terraform adopted all 12 AWS resources
in it (security groups and the cross-stack DB ingress rule, ALB, target group, listener, IAM role,
policy, attachment and instance profile, launch template, ASG), so all of them get
protect=False and retain_on_delete=True.

Step 1 changes only state flags. Step 2 removes the code; Pulumi then forgets the resources
("delete [retain]") and never calls AWS. This is the last stack to let go.
"""

import pulumi


def _release(args: pulumi.ResourceTransformArgs) -> pulumi.ResourceTransformResult | None:
    if not args.type_.startswith("aws:"):
        return None
    opts = pulumi.ResourceOptions.merge(
        args.opts, pulumi.ResourceOptions(protect=False, retain_on_delete=True)
    )
    return pulumi.ResourceTransformResult(props=args.props, opts=opts)


def register() -> None:
    pulumi.runtime.register_resource_transform(_release)
