# Import report

Source: `data.stack-export.json`

| | Count |
|---|---|
| Mapped (import blocks written) | 9 |
| Skipped | 5 |
| Other waves | 0 |
| **Unmapped** | **0** |
| **Errors** | **0** |

## Mapped

Physical names are the real, auto-generated ones from the export. The HCL must use them
literally (a `name_prefix` would force a replacement).

| Pulumi resource | Terraform address | Import ID | Physical names |
|---|---|---|---|
| `aws:secretsmanager/secret:Secret` `db-connection` | `aws_secretsmanager_secret.db_connection` | `arn:aws:secretsmanager:eu-north-1:${data.aws_caller_identity.current.account_id}:secret:db-connection-5b0962e-VVw6HP` | `outputs.name` = `db-connection-5b0962e` |
| `aws:rds/parameterGroup:ParameterGroup` `db` | `aws_db_parameter_group.main` | `db-173e4b7` | `outputs.name` = `db-173e4b7` |
| `aws:rds/subnetGroup:SubnetGroup` `db` | `aws_db_subnet_group.main` | `db-e0efc32` | `outputs.name` = `db-e0efc32` |
| `aws:ec2/securityGroup:SecurityGroup` `db` | `aws_security_group.db` | `sg-026a9138e23f35167` | `outputs.name` = `db-32a0b66` |
| `aws:s3/bucket:Bucket` `artifacts` | `aws_s3_bucket.artifacts` | `artifacts-c44cadd` | `outputs.bucket` = `artifacts-c44cadd` |
| `aws:s3/bucketPublicAccessBlock:BucketPublicAccessBlock` `artifacts` | `aws_s3_bucket_public_access_block.artifacts` | `artifacts-c44cadd` | — |
| `aws:s3/bucketServerSideEncryptionConfiguration:BucketServerSideEncryptionConfiguration` `artifacts` | `aws_s3_bucket_server_side_encryption_configuration.artifacts` | `artifacts-c44cadd` | — |
| `aws:s3/bucketVersioning:BucketVersioning` `artifacts` | `aws_s3_bucket_versioning.artifacts` | `artifacts-c44cadd` | — |
| `aws:rds/instance:Instance` `db` | `aws_db_instance.main` | `dbafe69c3` | `outputs.identifier` = `dbafe69c3` |

## Skipped

| Pulumi resource | Reason |
|---|---|
| `pulumi:pulumi:Stack` `data-prod` | component (not an AWS resource) |
| `pulumi:providers:pulumi` `default` | Pulumi-internal object |
| `pulumi:pulumi:StackReference` `organization/network/prod` | Pulumi-internal object |
| `pulumi:providers:aws` `default_7_53_0` | Pulumi-internal object |
| `aws:secretsmanager/secretVersion:SecretVersion` `db-connection` | not imported: importing would copy the secret value into Terraform state. Released from Pulumi, left unmanaged until step 16 manages it as a write-only argument (ADR-0003) |
