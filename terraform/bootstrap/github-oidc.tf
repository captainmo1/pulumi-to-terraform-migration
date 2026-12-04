# GitHub Actions authenticates with short-lived OIDC tokens: no AWS keys stored anywhere.
#
#   plan role  - read-only, usable from pull requests and from main (nightly drift check)
#   apply role - only from jobs that run in the "prod" GitHub environment; that environment only
#                allows the main branch and needs a reviewer's approval (configured in step 9)

locals {
  oidc_host = "token.actions.githubusercontent.com"
  repo_sub  = var.github_oidc_subject_prefix
}

data "aws_caller_identity" "current" {}

resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://${local.oidc_host}"
  client_id_list = ["sts.amazonaws.com"]
  # No thumbprint_list: AWS validates GitHub's certificate chain itself.
}

data "aws_iam_policy_document" "trust_plan" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }
    condition {
      test     = "StringEquals"
      variable = "${local.oidc_host}:aud"
      values   = ["sts.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "${local.oidc_host}:sub"
      values   = ["${local.repo_sub}:pull_request", "${local.repo_sub}:ref:refs/heads/main"]
    }
  }
}

data "aws_iam_policy_document" "trust_apply" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }
    condition {
      test     = "StringEquals"
      variable = "${local.oidc_host}:aud"
      values   = ["sts.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "${local.oidc_host}:sub"
      values   = ["${local.repo_sub}:environment:prod"]
    }
  }
}

resource "aws_iam_role" "plan" {
  name                 = "github-terraform-plan"
  description          = "Terraform plan from GitHub Actions (PRs, main): read-only"
  assume_role_policy   = data.aws_iam_policy_document.trust_plan.json
  max_session_duration = 3600
}

resource "aws_iam_role" "apply" {
  name                 = "github-terraform-apply"
  description          = "Terraform apply from GitHub Actions (prod environment only)"
  assume_role_policy   = data.aws_iam_policy_document.trust_apply.json
  max_session_duration = 3600
}

# Plan: read everything, plus what reading state with locking needs: read the state objects,
# write/delete only the lock files, and use the state key.
resource "aws_iam_role_policy_attachment" "plan_readonly" {
  role       = aws_iam_role.plan.name
  policy_arn = "arn:aws:iam::aws:policy/ReadOnlyAccess"
}

data "aws_iam_policy_document" "plan_state" {
  statement {
    sid       = "ListStateBucket"
    actions   = ["s3:ListBucket"]
    resources = [aws_s3_bucket.state.arn]
  }
  statement {
    sid       = "ReadState"
    actions   = ["s3:GetObject"]
    resources = [for l in var.layers : "${aws_s3_bucket.state.arn}/${l}/terraform.tfstate"]
  }
  statement {
    sid       = "LockFiles"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
    resources = [for l in var.layers : "${aws_s3_bucket.state.arn}/${l}/terraform.tfstate.tflock"]
  }
  statement {
    sid       = "StateKey"
    actions   = ["kms:Decrypt", "kms:GenerateDataKey"]
    resources = [aws_kms_key.state.arn]
  }
  # terraform/data feeds the database password to write-only arguments from an ephemeral read of
  # this secret, and Terraform opens ephemeral resources during plan too (ADR-0006). This one
  # secret only; the value never reaches state, plan files or logs.
  statement {
    sid       = "ReadDbConnectionSecret"
    actions   = ["secretsmanager:GetSecretValue"]
    resources = ["arn:aws:secretsmanager:${var.region}:${data.aws_caller_identity.current.account_id}:secret:${var.db_secret_name}-*"]
  }
}

resource "aws_iam_role_policy" "plan_state" {
  name   = "terraform-state"
  role   = aws_iam_role.plan.id
  policy = data.aws_iam_policy_document.plan_state.json
}

# Apply: Terraform here creates VPCs, databases and IAM roles, which in practice means
# administrator rights. Accepted for one environment and one repo, with the trust policy and
# the environment approval as the controls (ADR-0004).
resource "aws_iam_role_policy_attachment" "apply_admin" {
  role       = aws_iam_role.apply.name
  policy_arn = "arn:aws:iam::aws:policy/AdministratorAccess"
}
