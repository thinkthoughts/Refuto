#!/usr/bin/env bash
# RLT-REFUTO-001C-R1: ACCEPT.sh WORKSPACE (a directory that does not exist yet)
# Expected: exit 3 with one BLOCKED check, helpers.frozen. Exit 1 is a failure; exit 2 means it could not start.
set -uo pipefail
[ $# -eq 1 ] || { echo "usage: ACCEPT.sh WORKSPACE" >&2; exit 2; }
here=$(cd "${BASH_SOURCE[0]%/*}" && pwd)
short=0
for tool in git uv lake curl python3; do
  command -v "$tool" >/dev/null 2>&1 || { echo "[CANNOT START] missing tool: $tool" >&2; short=1; }
done
[ ! -e "$1" ] || { echo "[CANNOT START] $1 exists; give a fresh workspace" >&2; short=1; }
[ "$short" = 0 ] || exit 2
for sealed in "$here/../001c" "$here"; do
  (cd "$sealed" && sha256sum -c --quiet MANIFEST.sha256) || { echo "[FAIL] sealed files: $sealed"; exit 1; }
done
git -C "$here/../001c" diff --quiet 2c36ab2e73fb2f5e6e68a96e9a8faf98ffe3cceb -- . || { echo "[FAIL] 001c changed"; exit 1; }
echo "[PASS] original 001C and R1 files as sealed"
exec uv run --no-project --python 3.14 "$here/verify_r1.py" "$1"
