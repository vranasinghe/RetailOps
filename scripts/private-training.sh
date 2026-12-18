#!/usr/bin/env bash
# Only for an authorized disposable runner with an offline uv cache.
set -euo pipefail
umask 077
[[ "${GITHUB_REF:-}" == refs/heads/main && "${GITHUB_EVENT_NAME:-}" == workflow_dispatch ]]
test -d /private/m5
test -s /private/m5.local.yaml
work=$(mktemp -d "${RUNNER_TEMP:?}/private-training.XXXXXXXX")
exec > "$work/training.log" 2>&1
git clone --no-local --no-checkout -- "${GITHUB_WORKSPACE:?}" "$work/project"
cd "$work/project"
git checkout --detach "${GITHUB_SHA:?}"
git remote remove origin
test ! -e data/raw/m5
mkdir -p data/raw
cp -R /private/m5 data/raw/m5
cp /private/m5.local.yaml configs/m5.local.yaml
uv sync --offline --frozen --no-dev
uv run --offline --frozen --no-dev python -m scripts.run_phase11
