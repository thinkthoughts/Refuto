#!/usr/bin/env bash
# RLT-REFUTO-001B2 consolidated acceptance: ACCEPT.sh WORKSPACE
# Checks tools and resources, then the sealed evidence, then reruns the frozen candidate. Exit status as in README.md.
set -uo pipefail
[ $# -eq 1 ] || { echo "usage: ACCEPT.sh WORKSPACE" >&2; exit 2; }
registered=a2a3179ac98c8ac8d3508631651c98576df118df
candidate=26d94f867a288608f56cb837ff34a2f6eae7bbe4
here=$(cd "${BASH_SOURCE[0]%/*}" && pwd)
"$here/harness/accept.sh" --preflight "$1" || exit 2
(cd "$here" && sha256sum -c --quiet MANIFEST.sha256) || { echo "[FAIL] sealed evidence"; exit 1; }
echo "[PASS] sealed evidence"
git -C "$here" diff --quiet "$registered" -- registration.json README.md fixtures ||
  { echo "[FAIL] the contract changed after registration"; exit 1; }
git -C "$here" diff --quiet "$candidate" -- registration.json README.md fixtures AMENDMENTS.md amendment-001.json harness ||
  { echo "[FAIL] the harness changed after the candidate"; exit 1; }
echo "[PASS] contract as registered, amendment and harness as in the candidate"
exec "$here/harness/accept.sh" "$1"
