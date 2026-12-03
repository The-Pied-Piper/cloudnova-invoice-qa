#!/usr/bin/env bash
# Developer command runner: dispatches each command to its script in scripts/.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

usage() {
  cat <<'EOF'
Usage: ./dev.sh <command> [args...]

Commands:
  lint     Run the linters
  format   Check formatting
  types    Run the type checker
  test     Run the tests
  check    Run lint, format, types and test, then print a summary

Extra args go to the underlying tool. check takes no args.
EOF
}

run() {
  local cmd="$1"
  shift
  case "$cmd" in
    lint)   "$root/scripts/lint.sh" "$@" ;;
    format) "$root/scripts/format-check.sh" "$@" ;;
    types)  "$root/scripts/types.sh" "$@" ;;
    test)   "$root/scripts/test.sh" "$@" ;;
  esac
}

check() {
  local cmd failed=0 summary=""
  for cmd in lint format types test; do
    echo "==> $cmd"
    if run "$cmd"; then
      summary+="PASS  $cmd"$'\n'
    else
      summary+="FAIL  $cmd"$'\n'
      failed=1
    fi
  done
  printf '\nSummary:\n%s' "$summary"
  return "$failed"
}

case "${1:-}" in
  -h|--help)
    usage
    ;;
  lint|format|types|test)
    run "$@"
    ;;
  check)
    if [ "$#" -gt 1 ]; then
      echo "check takes no arguments" >&2
      exit 2
    fi
    check
    ;;
  "")
    usage >&2
    exit 2
    ;;
  *)
    echo "Unknown command: $1" >&2
    usage >&2
    exit 2
    ;;
esac
