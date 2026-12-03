#!/usr/bin/env bash
# Type check: runs mypy over the repo.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

exec uv run mypy . "$@"
