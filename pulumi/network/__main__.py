"""Legacy network layer: one awsx VPC, 2 AZs, public + private subnets, a single NAT gateway."""

import pulumi_awsx as awsx
import tagging

import pulumi

tagging.register()

config = pulumi.Config()
cidr = config.require("vpcCidr")
# Explicit AZ names, not "the first two": a lookup could change under us and produce a diff
# during adoption.
azs = config.require_object("availabilityZones")

vpc = awsx.ec2.Vpc(
    "main",
    cidr_block=cidr,
    availability_zone_names=azs,
    enable_dns_hostnames=True,
    subnet_strategy=awsx.ec2.SubnetAllocationStrategy.AUTO,
    subnet_specs=[
        awsx.ec2.SubnetSpecArgs(type=awsx.ec2.SubnetType.PUBLIC, cidr_mask=24),
        awsx.ec2.SubnetSpecArgs(type=awsx.ec2.SubnetType.PRIVATE, cidr_mask=24),
    ],
    nat_gateways=awsx.ec2.NatGatewayConfigurationArgs(strategy=awsx.ec2.NatGatewayStrategy.SINGLE),
)

pulumi.export("vpc_id", vpc.vpc_id)
pulumi.export("vpc_cidr", cidr)
pulumi.export("availability_zones", azs)
pulumi.export("public_subnet_ids", vpc.public_subnet_ids)
pulumi.export("private_subnet_ids", vpc.private_subnet_ids)
