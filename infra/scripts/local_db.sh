#!/usr/bin/env bash
# Manages an isolated, project-scoped PostgreSQL + pgvector instance on port 5433
# when running natively on macOS/Linux without Docker Desktop.
set -euo pipefail
export LC_ALL=C
export LANG=C

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PGDATA="${ROOT_DIR}/.pgdata"
PGPORT="${POSTGRES_PORT:-5433}"
PGUSER="${POSTGRES_USER:-veritas}"
PGPASSWORD="${POSTGRES_PASSWORD:-veritas_dev_password}"
PGDB="${POSTGRES_DB:-veritas_db}"

# Prefer Homebrew postgresql@17 binaries if present, else PATH
if [[ -d "/usr/local/opt/postgresql@17/bin" ]]; then
  export PATH="/usr/local/opt/postgresql@17/bin:${PATH}"
elif [[ -d "/opt/homebrew/opt/postgresql@17/bin" ]]; then
  export PATH="/opt/homebrew/opt/postgresql@17/bin:${PATH}"
fi

ACTION="${1:-status}"

case "${ACTION}" in
  start)
    if [[ ! -f "${PGDATA}/PG_VERSION" ]]; then
      echo "Initializing isolated PostgreSQL cluster in ${PGDATA}..."
      mkdir -p "${PGDATA}"
      PWFILE="$(mktemp)"
      printf "%s" "${PGPASSWORD}" > "${PWFILE}"
      initdb -D "${PGDATA}" -U "${PGUSER}" --pwfile="${PWFILE}" --auth=scram-sha-256 --encoding=UTF8 --locale=C >/dev/null
      rm -f "${PWFILE}"
      cat >> "${PGDATA}/postgresql.conf" <<EOF
listen_addresses = 'localhost'
port = ${PGPORT}
unix_socket_directories = '/tmp'
EOF
    fi

    if pg_ctl -D "${PGDATA}" status >/dev/null 2>&1; then
      echo "PostgreSQL already running on port ${PGPORT}."
    else
      pg_ctl -D "${PGDATA}" -l "${PGDATA}/postgres.log" -w start
    fi

    export PGPASSWORD
    if ! psql -h localhost -p "${PGPORT}" -U "${PGUSER}" -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='${PGDB}'" | grep -q 1; then
      createdb -h localhost -p "${PGPORT}" -U "${PGUSER}" "${PGDB}"
    fi
    psql -h localhost -p "${PGPORT}" -U "${PGUSER}" -d "${PGDB}" -f "${ROOT_DIR}/infra/postgres/init.sql" >/dev/null
    echo "Database '${PGDB}' ready on localhost:${PGPORT} with pgvector enabled."
    ;;
  stop)
    if pg_ctl -D "${PGDATA}" status >/dev/null 2>&1; then
      pg_ctl -D "${PGDATA}" -m fast stop
    else
      echo "PostgreSQL is not running."
    fi
    ;;
  status)
    pg_ctl -D "${PGDATA}" status
    ;;
  *)
    echo "Usage: $0 {start|stop|status}"
    exit 1
    ;;
esac
