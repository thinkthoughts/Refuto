#!/usr/bin/env bash
# RLT-REFUTO-001A acceptance: harness/accept.sh WORKSPACE [--calibration]
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
exec uv run --no-project --python 3.14 "$here/rlt001a.py" "$@"
