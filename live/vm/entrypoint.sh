#!/bin/bash
set -euo pipefail

if [[ -z "${GUARD_SSH_PUBLIC_KEY:-}" ]]; then
  echo "GUARD_SSH_PUBLIC_KEY is required" >&2
  exit 1
fi

install -d -m 700 -o guard -g guard /home/guard/.ssh
printf '%s\n' "$GUARD_SSH_PUBLIC_KEY" > /home/guard/.ssh/authorized_keys
chown guard:guard /home/guard/.ssh/authorized_keys
chmod 600 /home/guard/.ssh/authorized_keys

if [[ -n "${DBAAS_PASSWORD:-}" ]]; then
  printf 'export DBAAS_PASSWORD=%q\n' "$DBAAS_PASSWORD" >> /home/guard/.profile
  printf 'DBAAS_PASSWORD=%s\n' "$DBAAS_PASSWORD" >> /etc/environment
fi

sed -i 's/^#\?Port .*/Port 2222/' /etc/ssh/sshd_config
sed -i 's/^#\?PasswordAuthentication .*/PasswordAuthentication no/' /etc/ssh/sshd_config
sed -i 's/^#\?PubkeyAuthentication .*/PubkeyAuthentication yes/' /etc/ssh/sshd_config
sed -i 's/^#\?PermitRootLogin .*/PermitRootLogin no/' /etc/ssh/sshd_config

exec /usr/sbin/sshd -D -e
