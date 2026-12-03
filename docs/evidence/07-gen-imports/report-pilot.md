# Import report

Source: `data.stack-export.json` (stack `data`, wave `pilot`)

| | Count |
|---|---|
| Mapped (import blocks written) | 4 |
| Skipped | 4 |
| Other waves | 6 |
| **Unmapped** | **0** |
| **Errors** | **0** |

## Mapped

Physical names are the real, auto-generated ones from the export. The HCL must use them
literally (a `name_prefix` would force a replacement).

| Pulumi resource | Terraform address | Import ID | Physical names |
|---|---|---|---|
| `aws:s3/bucket:Bucket` `artifacts` | `aws_s3_bucket.artifacts` | `artifacts-c44cadd` | `outputs.bucket` = `artifacts-c44cadd` |
| `aws:s3/bucketPublicAccessBlock:BucketPublicAccessBlock` `artifacts` | `aws_s3_bucket_public_access_block.artifacts` | `artifacts-c44cadd` | — |
| `aws:s3/bucketServerSideEncryptionConfiguration:BucketServerSideEncryptionConfiguration` `artifacts` | `aws_s3_bucket_server_side_encryption_configuration.artifacts` | `artifacts-c44cadd` | — |
| `aws:s3/bucketVersioning:BucketVersioning` `artifacts` | `aws_s3_bucket_versioning.artifacts` | `artifacts-c44cadd` | — |

## Skipped

| Pulumi resource | Reason |
|---|---|
| `pulumi:pulumi:Stack` `data-prod` | component (not an AWS resource) |
| `pulumi:providers:pulumi` `default` | Pulumi-internal object |
| `pulumi:pulumi:StackReference` `organization/network/prod` | Pulumi-internal object |
| `pulumi:providers:aws` `default_7_53_0` | Pulumi-internal object |

## Other waves

| Pulumi resource | Wave |
|---|---|
| `aws:secretsmanager/secret:Secret` `db-connection` | data |
| `aws:rds/parameterGroup:ParameterGroup` `db` | data |
| `aws:rds/subnetGroup:SubnetGroup` `db` | data |
| `aws:ec2/securityGroup:SecurityGroup` `db` | data |
| `aws:rds/instance:Instance` `db` | data |
| `aws:secretsmanager/secretVersion:SecretVersion` `db-connection` | data |
