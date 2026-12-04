# Rollback rehearsal (pilot): Terraform forgets the artifact bucket without destroying it. Pulumi
# has already imported it back into the data stack. `destroy = false` makes this a pure state
# removal ("forget"); the plan must show 0 to destroy.

removed {
  from = aws_s3_bucket.artifacts
  lifecycle {
    destroy = false
  }
}

removed {
  from = aws_s3_bucket_public_access_block.artifacts
  lifecycle {
    destroy = false
  }
}

removed {
  from = aws_s3_bucket_versioning.artifacts
  lifecycle {
    destroy = false
  }
}

removed {
  from = aws_s3_bucket_server_side_encryption_configuration.artifacts
  lifecycle {
    destroy = false
  }
}
