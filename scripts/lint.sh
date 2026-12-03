#!/usr/bin/env bash
# Lint: ruff check, then import-linter. Both run; fails if either fails.
# Extra args go to ruff only.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

status=0
uv run ruff check . "$@" || status=1
uv run lint-imports || status=1
exit "$status"
