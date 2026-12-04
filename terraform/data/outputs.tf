# Same names as the Pulumi data stack's outputs, so consumers switch source without other changes.

output "artifact_bucket" {
  value = aws_s3_bucket.artifacts.bucket
}

output "artifact_bucket_arn" {
  value = aws_s3_bucket.artifacts.arn
}
