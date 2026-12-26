#!/usr/bin/env bash
# RLT-REFUTO-001B2: harness/accept.sh WORKSPACE | harness/accept.sh --preflight DIRECTORY
# Names every missing tool and resource before anything runs, and exits 2 if there is one (finding F-007).
set -uo pipefail
here=$(cd "${BASH_SOURCE[0]%/*}" && pwd)
min_disk_mb=10000
min_memory_mb=6500
preflight() {
  local place=$1 short=0 tool package
  while read -r tool package; do
    command -v "$tool" >/dev/null 2>&1 && continue
    echo "[CANNOT START] missing tool: $tool ($package)" >&2
    short=1
  done <<'TOOLS'
git Debian/Ubuntu package git
uv https://docs.astral.sh/uv/
bwrap Debian/Ubuntu package bubblewrap
python3 Debian/Ubuntu package python3
sed Debian/Ubuntu package sed
tar Debian/Ubuntu package tar
df Debian/Ubuntu package coreutils
sha256sum Debian/Ubuntu package coreutils
TOOLS
  if command -v df >/dev/null 2>&1; then
    while [ ! -d "$place" ]; do place=${place%/*}; place=${place:-/}; done
    local disk memory key value rest
    disk=$(df -Pm "$place" | { read -r rest; read -r rest rest rest value rest; echo "$value"; })
    if [ "$disk" -lt "$min_disk_mb" ]; then
      echo "[CANNOT START] disk: $disk MB free at $place, $min_disk_mb MB needed" >&2
      short=1
    fi
    while read -r key value rest; do [ "$key" = MemAvailable: ] && memory=$((value / 1024)); done </proc/meminfo
    if [ "$memory" -lt "$min_memory_mb" ]; then
      echo "[CANNOT START] memory: $memory MB available, $min_memory_mb MB needed" >&2
      short=1
    fi
    [ "$short" = 0 ] && echo "[READY] $disk MB disk, $memory MB memory available"
  fi
  return "$short"
}
[ $# -ge 1 ] || { echo "usage: accept.sh WORKSPACE | accept.sh --preflight DIRECTORY" >&2; exit 2; }
if [ "$1" = --preflight ]; then
  place=${2:-$PWD}
else
  place=$1
fi
[ "${place#/}" != "$place" ] || place=$PWD/$place
preflight "$place" || exit 2
[ "$1" != --preflight ] || exit 0
exec uv run --no-project --python 3.14 "$here/rlt001b2.py" "$place" "${@:2}"
