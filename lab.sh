#!/usr/bin/env bash
# Discardable, loopback-only lab. The databases contain only the checked-in fixture.
set -euo pipefail
cd "$(dirname "$0")"
runtime=${DOCKER_CLI:-docker}
mode=${1:-demo}
case "$mode" in demo|json|test|check) ;; *) echo 'Use demo, json, test or check' >&2;exit 2 ;; esac
postgres= mongo=
cleanup() {
  if [[ -n "$mongo" ]]; then "$runtime" stop "$mongo" >/dev/null; fi
  if [[ -n "$postgres" ]]; then "$runtime" stop "$postgres" >/dev/null; fi
}
trap cleanup EXIT
trap 'exit 130' INT TERM
export POSTGRES_PASSWORD
POSTGRES_PASSWORD=$(python -c 'import secrets;print(secrets.token_urlsafe(40))')
postgres=$("$runtime" run --detach --rm --env POSTGRES_PASSWORD --env POSTGRES_DB=fjell_crossing \
  --tmpfs /var/lib/postgresql/data:size=256m -p 127.0.0.1::5432 \
  postgres@sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325)
mongo=$("$runtime" run --detach --rm --tmpfs /data/db:size=1200m --tmpfs /data/configdb:size=32m \
  -p 127.0.0.1::27017 mongo@sha256:409c6c0c62512e19f2b24460e17d5114ed147d555ef4b782d72c902cb816c81c \
  mongod --wiredTigerCacheSizeGB=0.25 --quiet)
export FJELL_CROSSING_PG FJELL_CROSSING_MONGO
FJELL_CROSSING_PG=$("$runtime" port "$postgres" 5432)
FJELL_CROSSING_MONGO=$("$runtime" port "$mongo" 27017)
for attempt in {1..60}; do
  if "$runtime" exec "$postgres" pg_isready -h 127.0.0.1 -U postgres -d fjell_crossing >/dev/null 2>&1 &&
     "$runtime" exec "$mongo" mongosh --norc --quiet --eval 'db.runCommand({ping:1}).ok' >/dev/null 2>&1; then
      break
  fi
  if (( attempt == 60 )); then echo 'Local services did not start' >&2;exit 1;fi
  sleep 1
done
case "$mode" in
  demo) python crossing.py ;;
  json) python crossing.py --json ;;
  test) python -m pytest -q --cov=crossing --cov-branch --cov-report=term-missing ;;
  check)
    python -m pytest -q --cov=crossing --cov-branch --cov-report=term-missing
    python crossing.py --check
    ;;
esac
