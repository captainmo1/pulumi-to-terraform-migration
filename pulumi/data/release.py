"""Wave release: Pulumi lets go of resources Terraform has adopted, without touching AWS (ADR-0003).

Two `pulumi up`s per wave, each previewed and approved:
  1. the resources listed here get protect=False and retain_on_delete=True: state flags only;
  2. their code is removed: Pulumi forgets them ("delete [retain]") and never calls AWS.

Registered after protection.register(), so it overrides protect for exactly these resources.
"""

import pulumi

# (Pulumi type, logical name) of every resource Terraform has adopted.
RELEASED = {
    # pilot wave (forward again after the rollback rehearsal)
    ("aws:s3/bucket:Bucket", "artifacts"),
    ("aws:s3/bucketPublicAccessBlock:BucketPublicAccessBlock", "artifacts"),
    ("aws:s3/bucketVersioning:BucketVersioning", "artifacts"),
    (
        "aws:s3/bucketServerSideEncryptionConfiguration:BucketServerSideEncryptionConfiguration",
        "artifacts",
    ),
    # data wave. The secret version is released but not adopted by Terraform (ADR-0003): it stays in
    # AWS, unmanaged, until step 16 manages it as a write-only argument.
    ("aws:ec2/securityGroup:SecurityGroup", "db"),
    ("aws:rds/subnetGroup:SubnetGroup", "db"),
    ("aws:rds/parameterGroup:ParameterGroup", "db"),
    ("aws:rds/instance:Instance", "db"),
    ("aws:secretsmanager/secret:Secret", "db-connection"),
    ("aws:secretsmanager/secretVersion:SecretVersion", "db-connection"),
}


def _release(args: pulumi.ResourceTransformArgs) -> pulumi.ResourceTransformResult | None:
    if (args.type_, args.name) not in RELEASED:
        return None
    opts = pulumi.ResourceOptions.merge(
        args.opts, pulumi.ResourceOptions(protect=False, retain_on_delete=True)
    )
    return pulumi.ResourceTransformResult(props=args.props, opts=opts)


def register() -> None:
    pulumi.runtime.register_resource_transform(_release)
