#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
set -a
source "${1:?external environment file}"
set +a
exec 9>"${2:?backup directory}/.lock"
flock -n 9
dc() {
  docker compose -f infrastructure/compose.yaml -f infrastructure/compose.vm.yaml --profile core --profile tracking --profile artifacts "$@"
}
trap 'dc start mlflow api web' EXIT
dc stop web api mlflow
.venv/bin/python infrastructure/recovery.py backup "$2"
dc run --rm --no-deps -T api touch data/backup.success
