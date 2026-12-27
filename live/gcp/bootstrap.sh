#!/bin/bash
# Idempotent guest prep for GCP live: localhost PostgreSQL + goss.
# Password comes from the environment. This script does not print it.
set -euo pipefail

if [[ -z "${DBAAS_PASSWORD:-}" ]]; then
  echo "DBAAS_PASSWORD is required" >&2
  exit 1
fi

if [[ "${DBAAS_PASSWORD}" == *$'\n'* ]]; then
  echo "DBAAS_PASSWORD must be a single line" >&2
  exit 1
fi

GOSS_VERSION="${GOSS_VERSION:-v0.4.9}"
ARCH="$(uname -m)"
case "$ARCH" in
  x86_64) GOSS_ARCH="amd64" ;;
  aarch64|arm64) GOSS_ARCH="arm64" ;;
  *)
    echo "unsupported architecture: $ARCH" >&2
    exit 1
    ;;
esac

export DEBIAN_FRONTEND=noninteractive

need_pkg=0
for bin in curl pg_isready psql; do
  if ! command -v "$bin" >/dev/null 2>&1; then
    need_pkg=1
  fi
done
if ! command -v goss >/dev/null 2>&1; then
  need_pkg=1
fi
if [[ "$need_pkg" -eq 1 ]] || ! dpkg -s postgresql >/dev/null 2>&1; then
  apt-get update
  apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    postgresql \
    postgresql-client
fi

if ! command -v goss >/dev/null 2>&1; then
  curl -fsSL -o /usr/local/bin/goss \
    "https://github.com/goss-org/goss/releases/download/${GOSS_VERSION}/goss-linux-${GOSS_ARCH}"
  chmod 0755 /usr/local/bin/goss
fi

PG_CONF="$(ls -1 /etc/postgresql/*/main/postgresql.conf | head -n 1)"
PG_HBA="$(ls -1 /etc/postgresql/*/main/pg_hba.conf | head -n 1)"
if [[ -z "$PG_CONF" || -z "$PG_HBA" ]]; then
  echo "postgresql config not found" >&2
  exit 1
fi

sed -i "s/^#\\?listen_addresses.*/listen_addresses = 'localhost'/" "$PG_CONF"
if ! grep -qE "^host[[:space:]]+guard[[:space:]]+guard[[:space:]]+127\\.0\\.0\\.1/32[[:space:]]+scram-sha-256" "$PG_HBA"; then
  printf '\nhost\tguard\tguard\t127.0.0.1/32\tscram-sha-256\n' >> "$PG_HBA"
fi

systemctl enable postgresql >/dev/null
systemctl restart postgresql

for _ in $(seq 1 30); do
  if sudo -u postgres pg_isready -q; then
    break
  fi
  sleep 1
done
sudo -u postgres pg_isready -q

SQL_PASS="${DBAAS_PASSWORD//\'/\'\'}"
sudo -u postgres psql -v ON_ERROR_STOP=1 <<SQL
DO \$\$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'guard') THEN
    CREATE ROLE guard LOGIN PASSWORD '${SQL_PASS}';
  ELSE
    ALTER ROLE guard WITH LOGIN PASSWORD '${SQL_PASS}';
  END IF;
END
\$\$;
SELECT 'CREATE DATABASE guard OWNER guard'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'guard')\gexec
GRANT ALL PRIVILEGES ON DATABASE guard TO guard;
SQL

sudo -u postgres pg_isready -h 127.0.0.1 -p 5432 -U guard -d guard
echo "bootstrap-ok"
