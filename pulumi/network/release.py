"""Wave release for the network stack (ADR-0003, ADR-0005): Terraform adopted every AWS resource in
it (the 20 children of the awsx VPC), so all of them get protect=False and retain_on_delete=True.

Step 1 changes only state flags. Step 2 removes the awsx code; Pulumi then forgets the resources
("delete [retain]") and the component and never calls AWS. The transform reaches the awsx children
because stack transforms apply to resources inside packaged components.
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
