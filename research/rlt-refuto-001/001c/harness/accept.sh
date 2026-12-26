#!/usr/bin/env bash
# RLT-REFUTO-001C: accept.sh WORKSPACE (a directory that does not exist yet). Names what is missing and exits 2.
set -uo pipefail
here=$(cd "${BASH_SOURCE[0]%/*}" && pwd)
[ $# -eq 1 ] || { echo "usage: accept.sh WORKSPACE" >&2; exit 2; }
short=0
for tool in git uv lake curl python3; do
  command -v "$tool" >/dev/null 2>&1 || { echo "[CANNOT START] missing tool: $tool" >&2; short=1; }
done
[ ! -e "$1" ] || { echo "[CANNOT START] $1 exists; give a fresh workspace" >&2; short=1; }
[ "$short" = 0 ] || exit 2
exec uv run --no-project --python 3.14 "$here/verify.py" "$1"
