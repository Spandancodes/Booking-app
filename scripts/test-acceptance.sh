#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
# Explicit project and file: never merge the development override or touch its volumes.
compose() { docker compose -p campus-acceptance -f compose.test.yaml "$@"; }
trap 'compose down --remove-orphans' EXIT INT TERM
compose run --build --rm backend-tests
compose up --build -d backend frontend
compose run --build --rm e2e
