#!/bin/sh
# Renders the static page with the instance ID and AZ.
# EC2: called by install.sh with INSTANCE_ID and AZ from IMDSv2.
# Compose: mounted into the nginx image's /docker-entrypoint.d/, INSTANCE_ID and AZ come from the environment.
set -eu
template="${INDEX_TEMPLATE:-/etc/write-counter/index.html.template}"
output="${INDEX_OUTPUT:-/usr/share/nginx/html/index.html}"
sed -e "s/__INSTANCE_ID__/${INSTANCE_ID:?}/g" -e "s/__AZ__/${AZ:?}/g" "$template" > "$output"
