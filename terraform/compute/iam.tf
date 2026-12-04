resource "aws_iam_role" "app" {
  name = "app-4298d58"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "ec2.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "app" {
  name = "app-044440d"
  role = aws_iam_role.app.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ReadDbSecret"
        Effect   = "Allow"
        Action   = "secretsmanager:GetSecretValue"
        Resource = local.data.db_secret_arn
      },
      {
        Sid      = "ReadAppArtifacts"
        Effect   = "Allow"
        Action   = "s3:GetObject"
        Resource = "${local.data.artifact_bucket_arn}/app/*"
      },
    ]
  })
}

# Shell access through Session Manager instead of SSH keys and an open port 22.
resource "aws_iam_role_policy_attachment" "ssm" {
  role       = aws_iam_role.app.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "app" {
  name = "app-d13de98"
  role = aws_iam_role.app.name
}
