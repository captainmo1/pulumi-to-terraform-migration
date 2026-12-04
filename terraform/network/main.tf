# Network layer, adopted from the Pulumi network stack (one awsx.ec2.Vpc) in the network wave
# (ADR-0003). Written to match exactly what awsx built: its "Auto" subnet strategy split the /16 by
# AZ (1a: 10.0.0.0/17, 1b: 10.0.128.0/17) and put a /24 public and a /24 private subnet in each half.
# Keys "1" and "2" mirror awsx's names (main-public-1, ...), so the import addresses stay readable.

locals {
  azs = {
    "1" = "eu-north-1a"
    "2" = "eu-north-1b"
  }
  subnets = {
    public = {
      "1" = "10.0.0.0/24"
      "2" = "10.0.128.0/24"
    }
    private = {
      "1" = "10.0.1.0/24"
      "2" = "10.0.129.0/24"
    }
  }
}

resource "aws_vpc" "main" {
  cidr_block           = "10.0.0.0/16"
  enable_dns_hostnames = true
  enable_dns_support   = true

  tags = {
    Name = "main"
  }
}

resource "aws_internet_gateway" "main" {
  vpc_id = aws_vpc.main.id

  tags = {
    Name = "main"
  }
}

# --- Public subnets: default route to the internet gateway -----------------------------------

resource "aws_subnet" "public" {
  for_each = local.subnets.public

  vpc_id                  = aws_vpc.main.id
  availability_zone       = local.azs[each.key]
  cidr_block              = each.value
  map_public_ip_on_launch = true

  tags = {
    Name       = "main-public-${each.key}"
    SubnetType = "Public"
  }
}

resource "aws_route_table" "public" {
  for_each = local.subnets.public

  vpc_id = aws_vpc.main.id

  tags = {
    Name       = "main-public-${each.key}"
    SubnetType = "Public"
  }
}

resource "aws_route_table_association" "public" {
  for_each = local.subnets.public

  subnet_id      = aws_subnet.public[each.key].id
  route_table_id = aws_route_table.public[each.key].id
}

resource "aws_route" "public_default" {
  for_each = local.subnets.public

  route_table_id         = aws_route_table.public[each.key].id
  destination_cidr_block = "0.0.0.0/0"
  gateway_id             = aws_internet_gateway.main.id
}

# --- One NAT gateway (in public subnet 1) for both private subnets -----------------------------

resource "aws_eip" "nat" {
  domain = "vpc"

  tags = {
    Name = "main-1"
  }
}

resource "aws_nat_gateway" "main" {
  allocation_id = aws_eip.nat.id
  subnet_id     = aws_subnet.public["1"].id

  tags = {
    Name = "main-1"
  }
}

# --- Private subnets: default route to the NAT gateway ----------------------------------------

resource "aws_subnet" "private" {
  for_each = local.subnets.private

  vpc_id            = aws_vpc.main.id
  availability_zone = local.azs[each.key]
  cidr_block        = each.value

  tags = {
    Name       = "main-private-${each.key}"
    SubnetType = "Private"
  }
}

resource "aws_route_table" "private" {
  for_each = local.subnets.private

  vpc_id = aws_vpc.main.id

  tags = {
    Name       = "main-private-${each.key}"
    SubnetType = "Private"
  }
}

resource "aws_route_table_association" "private" {
  for_each = local.subnets.private

  subnet_id      = aws_subnet.private[each.key].id
  route_table_id = aws_route_table.private[each.key].id
}

resource "aws_route" "private_default" {
  for_each = local.subnets.private

  route_table_id         = aws_route_table.private[each.key].id
  destination_cidr_block = "0.0.0.0/0"
  nat_gateway_id         = aws_nat_gateway.main.id
}
