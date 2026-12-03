# Import report

Source: `network.stack-export.json`

| | Count |
|---|---|
| Mapped (import blocks written) | 20 |
| Skipped | 5 |
| Other waves | 0 |
| **Unmapped** | **0** |
| **Errors** | **0** |

## Mapped

Physical names are the real, auto-generated ones from the export. The HCL must use them
literally (a `name_prefix` would force a replacement).

| Pulumi resource | Terraform address | Import ID | Physical names |
|---|---|---|---|
| `aws:ec2/vpc:Vpc` `main` | `aws_vpc.main` | `vpc-059ec81c1ea352544` | — |
| `aws:ec2/subnet:Subnet` `main-private-2` | `aws_subnet.private["2"]` | `subnet-0de0aeea5d004df6b` | `outputs.availabilityZone` = `eu-north-1b`, `outputs.cidrBlock` = `10.0.129.0/24` |
| `aws:ec2/subnet:Subnet` `main-private-1` | `aws_subnet.private["1"]` | `subnet-09d05b1559e7c7ef8` | `outputs.availabilityZone` = `eu-north-1a`, `outputs.cidrBlock` = `10.0.1.0/24` |
| `aws:ec2/internetGateway:InternetGateway` `main` | `aws_internet_gateway.main` | `igw-0a6f2345926a019ff` | — |
| `aws:ec2/routeTable:RouteTable` `main-private-2` | `aws_route_table.private["2"]` | `rtb-0bb4e2be06fc816a8` | — |
| `aws:ec2/routeTable:RouteTable` `main-private-1` | `aws_route_table.private["1"]` | `rtb-0816e01c1e8d92be8` | — |
| `aws:ec2/routeTableAssociation:RouteTableAssociation` `main-private-2` | `aws_route_table_association.private["2"]` | `subnet-0de0aeea5d004df6b/rtb-0bb4e2be06fc816a8` | — |
| `aws:ec2/subnet:Subnet` `main-public-1` | `aws_subnet.public["1"]` | `subnet-0819b0b19eb5400a1` | `outputs.availabilityZone` = `eu-north-1a`, `outputs.cidrBlock` = `10.0.0.0/24` |
| `aws:ec2/routeTableAssociation:RouteTableAssociation` `main-private-1` | `aws_route_table_association.private["1"]` | `subnet-09d05b1559e7c7ef8/rtb-0816e01c1e8d92be8` | — |
| `aws:ec2/subnet:Subnet` `main-public-2` | `aws_subnet.public["2"]` | `subnet-09e933e16070d2833` | `outputs.availabilityZone` = `eu-north-1b`, `outputs.cidrBlock` = `10.0.128.0/24` |
| `aws:ec2/routeTable:RouteTable` `main-public-1` | `aws_route_table.public["1"]` | `rtb-07f8c195de1613a6f` | — |
| `aws:ec2/eip:Eip` `main-1` | `aws_eip.nat` | `eipalloc-04b8b310938847b98` | — |
| `aws:ec2/routeTable:RouteTable` `main-public-2` | `aws_route_table.public["2"]` | `rtb-0116bfe5b65b5e06d` | — |
| `aws:ec2/routeTableAssociation:RouteTableAssociation` `main-public-1` | `aws_route_table_association.public["1"]` | `subnet-0819b0b19eb5400a1/rtb-07f8c195de1613a6f` | — |
| `aws:ec2/route:Route` `main-public-1` | `aws_route.public_default["1"]` | `rtb-07f8c195de1613a6f_0.0.0.0/0` | — |
| `aws:ec2/route:Route` `main-public-2` | `aws_route.public_default["2"]` | `rtb-0116bfe5b65b5e06d_0.0.0.0/0` | — |
| `aws:ec2/routeTableAssociation:RouteTableAssociation` `main-public-2` | `aws_route_table_association.public["2"]` | `subnet-09e933e16070d2833/rtb-0116bfe5b65b5e06d` | — |
| `aws:ec2/natGateway:NatGateway` `main-1` | `aws_nat_gateway.main` | `nat-05bfa37913f3a3238` | — |
| `aws:ec2/route:Route` `main-private-1` | `aws_route.private_default["1"]` | `rtb-0816e01c1e8d92be8_0.0.0.0/0` | — |
| `aws:ec2/route:Route` `main-private-2` | `aws_route.private_default["2"]` | `rtb-0bb4e2be06fc816a8_0.0.0.0/0` | — |

## Skipped

| Pulumi resource | Reason |
|---|---|
| `pulumi:pulumi:Stack` `network-prod` | component (not an AWS resource) |
| `pulumi:providers:awsx` `default_3_15_0` | Pulumi-internal object |
| `awsx:ec2:Vpc` `main` | component (not an AWS resource) |
| `pulumi:providers:aws` `default_7_53_0` | Pulumi-internal object |
| `pulumi:providers:pulumi` `default` | Pulumi-internal object |
