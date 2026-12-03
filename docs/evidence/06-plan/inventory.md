# Resource inventory (from `pulumi stack export`, 2026-12-03)

Generated from the three stack exports (kept out of git) and redacted. `Pulumi ID` is what Pulumi stores; Terraform's
import ID is often different (see ADR-0003). Pulumi-internal objects (stacks, providers, StackReferences) are counted
separately; they don't exist in AWS.

## network: 20 AWS resources

| Pulumi type | Logical name | Pulumi ID | Wave | Terraform layer |
|---|---|---|---|---|
| `aws:ec2/eip:Eip` | `main-1` | `eipalloc-04b8b310938847b98` | network | network |
| `aws:ec2/internetGateway:InternetGateway` | `main` | `igw-0a6f2345926a019ff` | network | network |
| `aws:ec2/natGateway:NatGateway` | `main-1` | `nat-05bfa37913f3a3238` | network | network |
| `aws:ec2/route:Route` | `main-private-1` | `r-rtb-0816e01c1e8d92be81080289494` | network | network |
| `aws:ec2/route:Route` | `main-private-2` | `r-rtb-0bb4e2be06fc816a81080289494` | network | network |
| `aws:ec2/route:Route` | `main-public-1` | `r-rtb-07f8c195de1613a6f1080289494` | network | network |
| `aws:ec2/route:Route` | `main-public-2` | `r-rtb-0116bfe5b65b5e06d1080289494` | network | network |
| `aws:ec2/routeTable:RouteTable` | `main-private-1` | `rtb-0816e01c1e8d92be8` | network | network |
| `aws:ec2/routeTable:RouteTable` | `main-private-2` | `rtb-0bb4e2be06fc816a8` | network | network |
| `aws:ec2/routeTable:RouteTable` | `main-public-1` | `rtb-07f8c195de1613a6f` | network | network |
| `aws:ec2/routeTable:RouteTable` | `main-public-2` | `rtb-0116bfe5b65b5e06d` | network | network |
| `aws:ec2/routeTableAssociation:RouteTableAssociation` | `main-private-1` | `rtbassoc-0b31d44fb0aa58315` | network | network |
| `aws:ec2/routeTableAssociation:RouteTableAssociation` | `main-private-2` | `rtbassoc-0682146dbab5e34d0` | network | network |
| `aws:ec2/routeTableAssociation:RouteTableAssociation` | `main-public-1` | `rtbassoc-0d516a47800d474e0` | network | network |
| `aws:ec2/routeTableAssociation:RouteTableAssociation` | `main-public-2` | `rtbassoc-0f72b63c15f8f3bf5` | network | network |
| `aws:ec2/subnet:Subnet` | `main-private-1` | `subnet-09d05b1559e7c7ef8` | network | network |
| `aws:ec2/subnet:Subnet` | `main-private-2` | `subnet-0de0aeea5d004df6b` | network | network |
| `aws:ec2/subnet:Subnet` | `main-public-1` | `subnet-0819b0b19eb5400a1` | network | network |
| `aws:ec2/subnet:Subnet` | `main-public-2` | `subnet-09e933e16070d2833` | network | network |
| `aws:ec2/vpc:Vpc` | `main` | `vpc-059ec81c1ea352544` | network | network |

Not in AWS: `awsx:ec2:Vpc`, `pulumi:providers:aws`, `pulumi:providers:awsx`, `pulumi:providers:pulumi`, `pulumi:pulumi:Stack`

## data: 10 AWS resources

| Pulumi type | Logical name | Pulumi ID | Wave | Terraform layer |
|---|---|---|---|---|
| `aws:ec2/securityGroup:SecurityGroup` | `db` | `sg-026a9138e23f35167` | data | data |
| `aws:rds/instance:Instance` | `db` | `db-IVQ23M3Z3V5A4C5SUZXZZSHQ3M` | data | data |
| `aws:rds/parameterGroup:ParameterGroup` | `db` | `db-173e4b7` | data | data |
| `aws:rds/subnetGroup:SubnetGroup` | `db` | `db-e0efc32` | data | data |
| `aws:s3/bucket:Bucket` | `artifacts` | `artifacts-c44cadd` | pilot | data |
| `aws:s3/bucketPublicAccessBlock:BucketPublicAccessBlock` | `artifacts` | `artifacts-c44cadd` | pilot | data |
| `aws:s3/bucketServerSideEncryptionConfiguration:BucketServerSideEncryptionConfiguration` | `artifacts` | `artifacts-c44cadd` | pilot | data |
| `aws:s3/bucketVersioning:BucketVersioning` | `artifacts` | `artifacts-c44cadd` | pilot | data |
| `aws:secretsmanager/secret:Secret` | `db-connection` | `arn:aws:secretsmanager:eu-north-1:<ACCOUNT_ID>:secret:db-connection-5b0962e-VVw6HP` | data | data |
| `aws:secretsmanager/secretVersion:SecretVersion` | `db-connection` | `arn:aws:secretsmanager:eu-north-1:<ACCOUNT_ID>:secret:db-connection-5b0962e-VVw6HP|terraform-0Ch09fzzpGx06whWaq4Y85GcwN` | data (released, not imported; see ADR-0003) | — |

Not in AWS: `pulumi:providers:aws`, `pulumi:providers:pulumi`, `pulumi:pulumi:StackReference`, `pulumi:pulumi:Stack`

## compute: 12 AWS resources

| Pulumi type | Logical name | Pulumi ID | Wave | Terraform layer |
|---|---|---|---|---|
| `aws:autoscaling/group:Group` | `web` | `web-4771def` | compute | compute |
| `aws:ec2/launchTemplate:LaunchTemplate` | `app` | `lt-0b6d74502060a5a29` | compute | compute |
| `aws:ec2/securityGroup:SecurityGroup` | `alb` | `sg-0ee774ea9bc97a86f` | compute | compute |
| `aws:ec2/securityGroup:SecurityGroup` | `app` | `sg-0bfca8c54c1f72209` | compute | compute |
| `aws:iam/instanceProfile:InstanceProfile` | `app` | `app-d13de98` | compute | compute |
| `aws:iam/role:Role` | `app` | `app-4298d58` | compute | compute |
| `aws:iam/rolePolicy:RolePolicy` | `app` | `app-4298d58:app-044440d` | compute | compute |
| `aws:iam/rolePolicyAttachment:RolePolicyAttachment` | `app-ssm` | `app-4298d58/arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore` | compute | compute |
| `aws:lb/listener:Listener` | `http` | `arn:aws:elasticloadbalancing:eu-north-1:<ACCOUNT_ID>:listener/app/web-f74b0f6/51f8559e2fdce3e6/e2b2ec3248ba7fb5` | compute | compute |
| `aws:lb/loadBalancer:LoadBalancer` | `web` | `arn:aws:elasticloadbalancing:eu-north-1:<ACCOUNT_ID>:loadbalancer/app/web-f74b0f6/51f8559e2fdce3e6` | compute | compute |
| `aws:lb/targetGroup:TargetGroup` | `web` | `arn:aws:elasticloadbalancing:eu-north-1:<ACCOUNT_ID>:targetgroup/web-b78a423/49c51b168f85d698` | compute | compute |
| `aws:vpc/securityGroupIngressRule:SecurityGroupIngressRule` | `app-to-db` | `sgr-03d75f375fa327c30` | compute | compute |

Not in AWS: `pulumi:providers:aws`, `pulumi:providers:pulumi`, `pulumi:pulumi:StackReference`, `pulumi:pulumi:Stack`

**Total: 42 AWS resources.**
