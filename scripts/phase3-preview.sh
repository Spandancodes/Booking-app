#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
project="campus-phase3-preview-$(python3 -c 'import uuid;print(uuid.uuid4().hex)')"
preview() {
    docker compose -p "$project" -f compose.test.yaml -f compose.phase3-preview.yaml "$@"
}
preview config --quiet
docker info --format '{{.ServerVersion}}'
mkdir -p .artifacts/phase-3-preview/reports
printf '%s\n' "$project" >.artifacts/phase-3-preview/project.txt
preview up --build --wait -d frontend
preview run --build --rm e2e npm run test:e2e -- --grep DISCOVERY-E2E
python3 scripts/phase3-gallery.py
preview -f compose.phase3-local.yaml up -d --wait frontend
printf 'Local preview http://127.0.0.1:3410/ (%s)\n' "$project"
