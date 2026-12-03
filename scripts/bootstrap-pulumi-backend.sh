#!/bin/bash
# Creates what the legacy Pulumi setup needs before its first `pulumi up`. Idempotent: safe to re-run.
#   - S3 state bucket: versioning, SSE-KMS, public access block, TLS-only policy
#   - KMS key + alias for Pulumi's awskms secrets provider (also encrypts the bucket)
#   - AWS Budget with email alerts (actual 50/80/100%, forecast 100%)
#
# Usage: BUDGET_EMAIL=you@example.com scripts/bootstrap-pulumi-backend.sh
# Credentials come from the AWS_PROFILE in mise.toml (p2tf, short-lived `aws login` credentials).
# Optional: AWS_REGION (eu-north-1, the account's home region; see ADR-0002), BUDGET_LIMIT_USD (50), PULUMI_STATE_BUCKET (pulumi-state-<account>-<region>)
#
# The email and the account ID are read at run time and never written to the repo.
set -euo pipefail

: "${BUDGET_EMAIL:?set BUDGET_EMAIL to the address that should receive budget alerts}"
region="${AWS_REGION:-eu-north-1}"
limit="${BUDGET_LIMIT_USD:-50}"
alias_name="alias/pulumi-secrets"
budget_name="pulumi-to-terraform-migration"

account="$(aws sts get-caller-identity --query Account --output text)"
bucket="${PULUMI_STATE_BUCKET:-pulumi-state-${account}-${region}}"
log() { printf '==> %s\n' "$*"; }

# --- KMS key (first, so the bucket can use it) -------------------------------
if key_arn="$(aws kms describe-key --region "$region" --key-id "$alias_name" --query KeyMetadata.Arn --output text 2>/dev/null)"; then
  log "KMS key $alias_name exists"
else
  log "creating KMS key $alias_name"
  key_arn="$(aws kms create-key --region "$region" \
    --description "Pulumi secrets provider and state bucket encryption" \
    --tags TagKey=Project,TagValue=write-counter TagKey=Environment,TagValue=prod \
           TagKey=Repository,TagValue=pulumi-to-terraform-migration \
    --query KeyMetadata.Arn --output text)"
  aws kms create-alias --region "$region" --alias-name "$alias_name" --target-key-id "$key_arn"
fi
aws kms enable-key-rotation --region "$region" --key-id "$key_arn"

# --- State bucket --------------------------------------------------------------
if aws s3api head-bucket --bucket "$bucket" 2>/dev/null; then
  log "bucket $bucket exists"
else
  log "creating bucket $bucket"
  if [[ "$region" == "us-east-1" ]]; then
    aws s3api create-bucket --bucket "$bucket" --region "$region"
  else
    aws s3api create-bucket --bucket "$bucket" --region "$region" \
      --create-bucket-configuration "LocationConstraint=$region"
  fi
fi
aws s3api put-public-access-block --bucket "$bucket" --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3api put-bucket-ownership-controls --bucket "$bucket" \
  --ownership-controls 'Rules=[{ObjectOwnership=BucketOwnerEnforced}]'
aws s3api put-bucket-versioning --bucket "$bucket" --versioning-configuration Status=Enabled
aws s3api put-bucket-encryption --bucket "$bucket" --server-side-encryption-configuration \
  "{\"Rules\":[{\"ApplyServerSideEncryptionByDefault\":{\"SSEAlgorithm\":\"aws:kms\",\"KMSMasterKeyID\":\"$key_arn\"},\"BucketKeyEnabled\":true}]}"
aws s3api put-bucket-policy --bucket "$bucket" --policy "{
  \"Version\": \"2012-10-17\",
  \"Statement\": [{
    \"Sid\": \"DenyInsecureTransport\",
    \"Effect\": \"Deny\",
    \"Principal\": \"*\",
    \"Action\": \"s3:*\",
    \"Resource\": [\"arn:aws:s3:::$bucket\", \"arn:aws:s3:::$bucket/*\"],
    \"Condition\": {\"Bool\": {\"aws:SecureTransport\": \"false\"}}
  }]
}"
aws s3api put-bucket-tagging --bucket "$bucket" --tagging \
  'TagSet=[{Key=Project,Value=write-counter},{Key=Environment,Value=prod},{Key=Repository,Value=pulumi-to-terraform-migration}]'

# --- Budget ----------------------------------------------------------------------
budget="{\"BudgetName\":\"$budget_name\",\"BudgetType\":\"COST\",\"TimeUnit\":\"MONTHLY\",
         \"BudgetLimit\":{\"Amount\":\"$limit\",\"Unit\":\"USD\"}}"
if aws budgets describe-budget --account-id "$account" --budget-name "$budget_name" >/dev/null 2>&1; then
  log "budget $budget_name exists, updating limit to \$$limit/month"
  aws budgets update-budget --account-id "$account" --new-budget "$budget"
else
  log "creating budget $budget_name (\$$limit/month)"
  notifications="["
  for spec in ACTUAL:50 ACTUAL:80 ACTUAL:100 FORECASTED:100; do
    notifications+="{\"Notification\":{\"NotificationType\":\"${spec%%:*}\",\"ComparisonOperator\":\"GREATER_THAN\",
      \"Threshold\":${spec##*:},\"ThresholdType\":\"PERCENTAGE\"},
      \"Subscribers\":[{\"SubscriptionType\":\"EMAIL\",\"Address\":\"$BUDGET_EMAIL\"}]},"
  done
  notifications="${notifications%,}]"
  aws budgets create-budget --account-id "$account" --budget "$budget" \
    --notifications-with-subscribers "$notifications"
fi

cat <<MSG

Done. Point Pulumi at the backend (keep it out of git: add this line under [env] in mise.local.toml):

  PULUMI_BACKEND_URL = "s3://${bucket}?region=${region}&awssdk=v2&profile=${AWS_PROFILE:-p2tf}"
  # secrets provider for new stacks:
  awskms://${alias_name}?region=${region}
MSG
