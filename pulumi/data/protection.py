"""Migration safety rail: `protect` every resource that holds data.

A protected resource can't be deleted by Pulumi, so a mistake during the migration (a refactor that
renames a resource, a wrong `pulumi destroy`) fails loudly instead of dropping the database. The
release step of each wave removes protection on purpose, one resource at a time, in a reviewed PR.
"""

import pulumi

STATEFUL = {
    "aws:rds/instance:Instance",
    "aws:secretsmanager/secret:Secret",
    "aws:secretsmanager/secretVersion:SecretVersion",
    "aws:s3/bucket:Bucket",
}


def _protect(args: pulumi.ResourceTransformArgs) -> pulumi.ResourceTransformResult | None:
    if args.type_ not in STATEFUL:
        return None
    opts = pulumi.ResourceOptions.merge(args.opts, pulumi.ResourceOptions(protect=True))
    return pulumi.ResourceTransformResult(props=args.props, opts=opts)


def register() -> None:
    pulumi.runtime.register_resource_transform(_protect)
