#!/usr/bin/env bash
# Tests: runs pytest.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

exec uv run pytest "$@"
