#!/usr/bin/env python3
"""Redact command output before it is committed as evidence.

Replaces AWS account IDs (any 12-digit number), email addresses, public IPv4 addresses (and the EC2
hostnames built from them), the account-specific part of RDS endpoints, and the local machine/user
name in `pulumi login` output. Resource IDs
(vpc-..., subnet-...) are kept on purpose: "IDs unchanged" is part of what the evidence proves.

Usage: scripts/redact.py < raw.log > redacted.log
"""

import ipaddress
import re
import sys

ACCOUNT = re.compile(r"(?<!\d)\d{12}(?!\d)")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
IPV4 = re.compile(r"(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?![\d.])")
EC2_HOST = re.compile(r"ec2-\d+-\d+-\d+-\d+\.[\w.-]+\.amazonaws\.com")
LOGIN = re.compile(r"Logged in to \S+ as \S+")
# RDS endpoints embed a per-account, per-region ID: <instance>.<id>.<region>.rds.amazonaws.com
RDS_ID = re.compile(r"(?<=\.)[a-z0-9]{12}(?=\.[a-z0-9-]+\.rds\.amazonaws\.com)")


def _ip(match: re.Match) -> str:
    try:
        ip = ipaddress.ip_address(match.group(1))
    except ValueError:
        return match.group(0)
    return match.group(0) if ip.is_private or ip.is_unspecified else "<PUBLIC_IP>"


def redact(text: str) -> str:
    text = EC2_HOST.sub("<PUBLIC_DNS>", text)
    text = EMAIL.sub("<EMAIL>", text)
    text = ACCOUNT.sub("<ACCOUNT_ID>", text)
    text = IPV4.sub(_ip, text)
    text = RDS_ID.sub("<RDS_ENDPOINT_ID>", text)
    return LOGIN.sub("Logged in to <HOST> as <USER>", text)


if __name__ == "__main__":
    sys.stdout.write(redact(sys.stdin.read()))
