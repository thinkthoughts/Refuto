#!/usr/bin/env bash
# RLT-REFUTO-001C independent replay: ACCEPT.sh WORKSPACE (a directory that does not exist yet)
# Exit 3 with one BLOCKED check, helpers.frozen, is the registered developer outcome. Exit 1 is a failure.
set -uo pipefail
[ $# -eq 1 ] || { echo "usage: ACCEPT.sh WORKSPACE" >&2; exit 2; }
candidate=176f1053b19bd40dbb29838a109f1ddaac66a909
here=$(cd "${BASH_SOURCE[0]%/*}" && pwd)
(cd "$here" && sha256sum -c --quiet MANIFEST.sha256) || { echo "[FAIL] sealed evidence"; exit 1; }
git -C "$here" diff --quiet "$candidate" -- registration.json README.md amendment-001.json harness ||
  { echo "[FAIL] the contract or harness changed after the candidate"; exit 1; }
echo "[PASS] sealed evidence; contract and harness as in the candidate"
exec "$here/harness/accept.sh" "$1"
