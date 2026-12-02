#!/bin/bash
# Installs the app on an Amazon Linux 2023 instance. Run as root by user data from the extracted tarball,
# after user data has written /etc/write-counter.env with DB_SECRET_ID and AWS_REGION.
# Idempotent: re-running it re-installs the same release.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"

dnf install -y nginx python3.12

# IMDSv2 only (the launch template requires tokens).
token="$(curl -sf -X PUT http://169.254.169.254/latest/api/token -H 'X-aws-ec2-metadata-token-ttl-seconds: 300')"
imds() { curl -sf -H "X-aws-ec2-metadata-token: ${token}" "http://169.254.169.254/latest/meta-data/$1"; }
INSTANCE_ID="$(imds instance-id)"
AZ="$(imds placement/availability-zone)"
export INSTANCE_ID AZ

id write-counter >/dev/null 2>&1 || useradd --system --no-create-home --shell /sbin/nologin write-counter

# App code + dependencies: prebuilt for aarch64/cp312 by `make app-dist`, so boot needs no PyPI access.
rm -rf /opt/write-counter
install -d /opt/write-counter
cp -r "${root}/vendor" /opt/write-counter/vendor

sed -i '/^INSTANCE_ID=/d; /^AZ=/d' /etc/write-counter.env
printf 'INSTANCE_ID=%s\nAZ=%s\n' "$INSTANCE_ID" "$AZ" >> /etc/write-counter.env
chmod 0644 /etc/write-counter.env  # holds a secret *ID*, never a secret

install -d /etc/write-counter
install -m 0644 "${root}/nginx/index.html.template" /etc/write-counter/index.html.template
install -m 0644 "${root}/nginx/nginx.conf" /etc/nginx/nginx.conf
sed 's/${APP_UPSTREAM}/127.0.0.1:8000/' "${root}/nginx/write-counter.conf.template" > /etc/nginx/conf.d/write-counter.conf
sh "${root}/deploy/render-index.sh"
nginx -t

install -m 0644 "${root}/deploy/write-counter.service" /etc/systemd/system/write-counter.service
systemctl daemon-reload
systemctl enable --now write-counter.service
systemctl enable nginx.service
systemctl restart nginx.service
