# Same names, and same list order (subnet 1 = eu-north-1a first), as the Pulumi network stack's
# outputs, so consumers switch source without any other change.

output "vpc_id" {
  value = aws_vpc.main.id
}

output "vpc_cidr" {
  value = aws_vpc.main.cidr_block
}

output "availability_zones" {
  value = [for k in sort(keys(local.azs)) : local.azs[k]]
}

output "public_subnet_ids" {
  value = [for k in sort(keys(aws_subnet.public)) : aws_subnet.public[k].id]
}

output "private_subnet_ids" {
  value = [for k in sort(keys(aws_subnet.private)) : aws_subnet.private[k].id]
}
