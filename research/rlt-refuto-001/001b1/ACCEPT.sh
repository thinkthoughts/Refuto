#!/usr/bin/env bash
# RLT-REFUTO-001B1 consolidated acceptance: ACCEPT.sh WORKSPACE
# Checks tools and resources, then the sealed evidence, then reruns the frozen candidate. Exit status as in README.md.
set -uo pipefail
[ $# -eq 1 ] || { echo "usage: ACCEPT.sh WORKSPACE" >&2; exit 2; }
registered=ecfe52aa562a68fd5e6b3eebdc5a64dd199bc027
candidate=1716cd5f3dec137d8c11b7573bbc5841faa815d3
here=$(cd "${BASH_SOURCE[0]%/*}" && pwd)
"$here/harness/accept.sh" --preflight "$1" || exit 2
(cd "$here" && sha256sum -c --quiet MANIFEST.sha256) || { echo "[FAIL] sealed evidence"; exit 1; }
echo "[PASS] sealed evidence"
git -C "$here" diff --quiet "$registered" -- registration.json README.md fixtures calibration ||
  { echo "[FAIL] the contract changed after registration"; exit 1; }
git -C "$here" diff --quiet "$candidate" -- registration.json README.md fixtures calibration harness ||
  { echo "[FAIL] the harness changed after the candidate"; exit 1; }
echo "[PASS] contract as registered, harness as in the candidate"
exec "$here/harness/accept.sh" "$1"
