#!/usr/bin/env bash
# Format check: fails if ruff would reformat any file. Changes nothing.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

exec uv run ruff format --check . "$@"
