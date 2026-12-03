"""Stack-wide tagging, the way many Pulumi codebases do it: one transform that touches every
resource.

Registered with `pulumi.runtime.register_resource_transform`, so it also reaches the children of
packaged components such as awsx.ec2.Vpc, which the older per-resource `transformations` option
cannot.

Each legacy project carries an identical copy of this file. The tag set must stay identical to the
Terraform `default_tags` (step 8), or adopting a resource would show a tag diff. It deliberately has
no "ManagedBy" tag: that tag would have to change during the migration, turning every import into
an update.
"""

import pulumi

TAGS = {
    "Project": "write-counter",
    "Environment": pulumi.get_stack(),
    "Repository": "pulumi-to-terraform-migration",
}

# Resource types that accept a `tags` input. Explicit on purpose: adding `tags` to a type that
# doesn't take it fails the deployment. A taggable type missing from this list would go untagged
# and show up as a tag diff when Terraform adopts it. The copies in every project stay identical
# (`make pulumi-check`), so the list is the union for all stacks.
TAGGABLE = {
    # network
    "aws:ec2/vpc:Vpc",
    "aws:ec2/subnet:Subnet",
    "aws:ec2/routeTable:RouteTable",
    "aws:ec2/internetGateway:InternetGateway",
    "aws:ec2/natGateway:NatGateway",
    "aws:ec2/eip:Eip",
    # data
    "aws:ec2/securityGroup:SecurityGroup",
    "aws:rds/instance:Instance",
    "aws:rds/subnetGroup:SubnetGroup",
    "aws:rds/parameterGroup:ParameterGroup",
    "aws:secretsmanager/secret:Secret",
    "aws:s3/bucket:Bucket",
    # compute (not the ASG: its tags are a list with propagate_at_launch, set in its own code)
    "aws:vpc/securityGroupIngressRule:SecurityGroupIngressRule",
    "aws:lb/loadBalancer:LoadBalancer",
    "aws:lb/targetGroup:TargetGroup",
    "aws:lb/listener:Listener",
    "aws:iam/role:Role",
    "aws:iam/instanceProfile:InstanceProfile",
    "aws:ec2/launchTemplate:LaunchTemplate",
}


def _add_tags(args: pulumi.ResourceTransformArgs) -> pulumi.ResourceTransformResult | None:
    if args.type_ not in TAGGABLE:
        return None
    existing = args.props.get("tags")
    props = dict(args.props)
    props["tags"] = pulumi.Output.from_input(existing).apply(lambda t: {**(t or {}), **TAGS})
    return pulumi.ResourceTransformResult(props=props, opts=args.opts)


def register() -> None:
    pulumi.runtime.register_resource_transform(_add_tags)
