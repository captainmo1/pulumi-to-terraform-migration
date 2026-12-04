# App artifact bucket, adopted from the Pulumi data stack in the pilot wave (ADR-0003).
# IaC owns the bucket, never the objects in it: those are deployments (`make publish-app`).

resource "aws_s3_bucket" "artifacts" {
  # The name Pulumi auto-generated; a new name (or bucket_prefix) would mean a new bucket.
  bucket = "artifacts-c44cadd"

  # force_destroy is deliberately absent at adoption: it lives only in state, so an import
  # can't read it and setting it here would turn the import into an update. It comes back in a
  # separate, state-only PR after the wave (ADR-0003, "state-only arguments").

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_s3_bucket_public_access_block" "artifacts" {
  bucket                  = aws_s3_bucket.artifacts.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}
