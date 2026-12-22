#!/usr/bin/env bash
# RLT-REFUTO-001A consolidated acceptance: ACCEPT.sh WORKSPACE [--calibration]
# Checks the sealed evidence, reruns the pinned candidate, replays the sealed certificates and checks the two
# benchmark evidence branches. Exit status as in README.md; any broken seal is 1.
set -uo pipefail
[ $# -ge 1 ] || { echo "usage: ACCEPT.sh WORKSPACE [--calibration]" >&2; exit 2; }
candidate=3155a19dd4044eac5e9605ab1c60b52a3ff4115b
pins=(
  "corrigenda 1b6034f0784ba7894e0915e8b4299e7ae05d87d2 caf36b5fe13dac373946331ca57203777f48ebf6199a6e6a486b2667e51568d2"
  "errata fe9e10839b012212be9f1433c278aee873f32615 fa51c6e05cb24576003dd1c2413bcfec1d549f5afccfc9e8f2cfc06ff97f20a3"
)
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
ws=$(realpath -m "$1")
shift
broken=0
(cd "$here" && sha256sum -c --quiet MANIFEST.sha256) && echo "[PASS] sealed evidence" ||
  { echo "[FAIL] sealed evidence"; exit 1; }
git -C "$here" diff --quiet "$candidate" -- harness goals calibration registration.json README.md &&
  echo "[PASS] harness, goals and registration are the candidate's" || { echo "[FAIL] candidate files changed"; exit 1; }
"$here/harness/accept.sh" "$ws" "$@"
status=$?
echo
for pin in "${pins[@]}"; do
  read -r name commit manifest <<<"$pin"
  place=$ws/sealed-$name
  mkdir -p "$place"
  if git -C "$ws/baseline/$name" archive "$commit" research/rlt-refuto-001/001a | tar -x --strip-components=3 -C "$place" &&
    (cd "$place" && echo "$manifest  MANIFEST.sha256" | sha256sum -c --quiet && sha256sum -c --quiet MANIFEST.sha256); then
    echo "[PASS] $name evidence at $commit"
  else
    echo "[FAIL] $name evidence at $commit"
    broken=1
  fi
done
[ "$broken" = 0 ] || status=1
echo "acceptance exit $status"
exit "$status"
