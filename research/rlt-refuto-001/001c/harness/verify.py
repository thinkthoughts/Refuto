#!/usr/bin/env python3
"""RLT-REFUTO-001C: bounded verification of Errata v1.1.0. Standard library only; the rules are in ../README.md.

Exit status: 0 all PASS; 1 any FAIL; 3 otherwise; 2 the run could not start.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

HERE: Path = Path(__file__).resolve().parent.parent
REG: dict[str, Any] = json.loads((HERE / "registration.json").read_text())
WANT: dict[str, Any] = REG["expected"]
SPARSE: list[str] = json.loads((HERE / "amendment-001.json").read_text())["changes"][1]["sparse"]


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def tree_pss_kb(root: int) -> int:
    """Memory of a process tree, with shared pages counted once."""
    parent: dict[int, int] = {}
    for entry in Path("/proc").iterdir():
        if entry.name.isdecimal():
            try:
                parent[int(entry.name)] = int((entry / "stat").read_text().rpartition(")")[2].split()[1])
            except OSError:
                continue
    total = 0
    for pid in parent:
        up = pid
        while up not in (root, 0, 1) and up in parent:
            up = parent[up]
        if up == root:
            try:
                total += sum(int(line.split()[1]) for line in Path(f"/proc/{pid}/smaps_rollup").read_text().splitlines()
                             if line.startswith("Pss:"))
            except OSError:
                continue
    return total


@dataclass
class Run:
    ws: Path
    tmp: Path
    checks: list[dict[str, Any]] = field(default_factory=list)
    commands: list[dict[str, Any]] = field(default_factory=list)
    facts: dict[str, Any] = field(default_factory=dict)

    @property
    def evidence(self) -> Path:
        return self.ws / "evidence"

    def cmd(self, name: str, argv: list[str | Path], cwd: Path, timeout: int = 300, **extra: str) -> tuple[int | None, bytes]:
        words = [str(word) for word in argv]
        place = self.evidence / "commands" / f"{len(self.commands):02d}-{name}"
        place.mkdir(parents=True)
        env = {**os.environ, "TMPDIR": str(self.tmp), "MATHLIB_CACHE_DIR": str(self.ws / "cache"), **extra}
        started, peak, stop = time.monotonic(), 0, threading.Event()
        with (place / "stdout.txt").open("wb") as out, (place / "stderr.txt").open("wb") as err:
            process = subprocess.Popen(words, cwd=cwd, env=env, stdout=out, stderr=err, start_new_session=True)

            def watch() -> None:
                nonlocal peak
                while not stop.wait(0.5):
                    peak = max(peak, tree_pss_kb(process.pid))

            thread = threading.Thread(target=watch)
            thread.start()
            code: int | None
            try:
                code = process.wait(timeout)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
                code = None
            stop.set()
            thread.join()
        row = {"name": name, "argv": words, "cwd": str(cwd), "exit": code, "seconds": round(time.monotonic() - started, 2),
               "peak_memory_mb": peak // 1024}
        (place / "command.json").write_text(json.dumps(row, indent=1) + "\n")
        self.commands.append(row)
        print(f"  $ {name}: exit {code} {row['seconds']}s {row['peak_memory_mb']}MB", flush=True)
        return code, (place / "stdout.txt").read_bytes()

    def check(self, id: str, status: bool | str, detail: str, expected: Any = None, observed: Any = None) -> bool:
        word = status if isinstance(status, str) else "PASS" if status else "FAIL"
        self.checks.append({"id": id, "status": word, "detail": detail, "expected": expected, "observed": observed})
        print(f"[{word}] {id}: {detail}", flush=True)
        return word == "PASS"


def sums(text: str) -> dict[str, str]:
    return {line[66:]: line[:64] for line in text.splitlines() if line.strip()}


def integrity(run: Run) -> bool:
    pin, errata = REG["errata"], run.ws / "errata"
    code, _ = run.cmd("clone-errata", ["git", "clone", "--quiet", pin["repository"], errata], run.ws)
    if code != 0:
        run.check("identity.errata", "BLOCKED", "the release could not be cloned")
        return False

    def git(*words: str, name: str) -> str:
        return run.cmd(name, ["git", "-C", errata, *words], run.ws)[1].decode()

    found = git("show-ref", "--tags", "-d", name="tags").split()
    refs = dict(zip(found[1::2], found[::2], strict=True))
    seen = [refs.get(f"refs/tags/{pin['tag']}"), refs.get(f"refs/tags/{pin['tag']}^{{}}"), refs.get(f"refs/tags/{pin['previous_tag']}^{{}}")]
    want = [pin["tag_object"], pin["commit"], pin["previous_tag_commit"]]
    run.check("identity.tag", seen == want, "annotated tag v1.1.0, its commit, and the untouched v1.0.0", want, seen)
    run.cmd("checkout", ["git", "-C", errata, "checkout", "--quiet", "--detach", pin["commit"]], run.ws)
    now = sums((errata / "SHA256SUMS").read_text())
    bad = [name for name, value in now.items() if not (errata / name).is_file() or digest((errata / name).read_bytes()) != value]
    run.check("sums.entries", len(now) == WANT["sums_entries"] and not bad, "every SHA256SUMS entry matches our own digest",
              WANT["sums_entries"], {"entries": len(now), "mismatched": bad})
    for label, commit in (("main", pin["previous_commit"]), ("tag", pin["previous_tag_commit"])):
        old = sums(git("show", f"{commit}:SHA256SUMS", name=f"previous-sums-{label}"))
        same = sum(now.get(name) == value for name, value in old.items())
        changed = sorted(name for name, value in old.items() if now.get(name) != value)
        seen_sums = {"previous": len(old), "unchanged": same, "changed": changed, "added": len(now.keys() - old.keys())}
        want_sums = {"previous": WANT["sums_previous_entries"], "unchanged": WANT["sums_unchanged"], "changed": WANT["sums_changed"],
                     "added": WANT["sums_added"]}
        run.check(f"sums.unchanged-{label}", seen_sums == want_sums,
                  f"entries of the previous {'revision db737b0' if label == 'main' else 'release v1.0.0'}", want_sums, seen_sums)
    helpers(run, errata)
    return True


def helpers(run: Run, errata: Path) -> None:
    names = sorted(path.name for path in (errata / "stage0").iterdir())
    run.check("helpers.count", len(names) == WANT["helper_modules"], "helper modules supplied", WANT["helper_modules"], names)
    refuto = run.ws / "refuto.git"
    run.cmd("clone-refuto", ["git", "clone", "--quiet", "--bare", REG["refuto"]["repository"], refuto], run.ws)
    run.cmd("fetch-refuto-all", ["git", "-C", refuto, "fetch", "--quiet", "origin", "+refs/*:refs/all/*"], run.ws)
    prefix = REG["refuto"]["frozen_prefix"]
    code, out = run.cmd("resolve-frozen", ["git", "-C", refuto, "rev-parse", "--verify", f"{prefix}^{{commit}}"], run.ws)
    if code != 0:
        _, listing = run.cmd("list-objects", ["git", "-C", refuto, "rev-list", "--all", "--objects"], run.ws)
        paths = [line for line in listing.decode().splitlines() if "stage0/" in line.lower() and line.endswith(".lean")]
        run.check("helpers.frozen", "BLOCKED", f"no public ref of Refuto reaches {prefix}, so byte identity cannot be checked "
                  "independently", 10, {"commits_reached": prefix in listing.decode(), "stage0_lean_files_in_public_history": paths})
        return
    commit = out.decode().strip()
    differ = []
    for name in names:
        code, blob = run.cmd(f"frozen-{name}", ["git", "-C", refuto, "show", f"{commit}:stage0/{name}"], run.ws)
        if code != 0 or blob != (errata / "stage0" / name).read_bytes():
            differ.append(name)
    run.check("helpers.frozen", not differ, f"byte-identical to Refuto {commit}", [], differ)


def inventory(run: Run) -> None:
    errata = run.ws / "errata"
    selection = json.loads((errata / "selection.json").read_text())
    upstreams = tomllib.loads((errata / "upstreams.toml").read_text())
    upstreams = upstreams.get("upstream", upstreams)
    developments = {row["name"]: row for row in selection["developments"]}
    manifests = {name: tomllib.loads((errata / row["manifest_file"]).read_text()) for name, row in developments.items()}
    rows, naming, unbound = [], [], []
    for item in selection["items"]:
        if item["witness_kind"] != "lean-closed":
            continue
        manifest = manifests[item["development"]]
        [edit] = [row for row in manifest["mutation"]["edit"] if row["id"] == item["edit_id"].partition("/")[2]]
        evidence = manifest["evidence"]
        witness, helper = ((errata / path).read_text() for path in (item["witness_file"], evidence["file"]))
        qualified = f"{evidence['namespace']}." in witness
        opened = any(line.startswith("open ") and evidence["namespace"] in line.split() for line in witness.splitlines())
        if qualified or opened:
            naming.append({"edit_id": item["edit_id"], "how": "qualified" if qualified else "opened"})
        words = helper.split()
        declared = any(words[i] == "theorem" and words[i + 1].rstrip(":") == edit["instance"] for i in range(len(words) - 1))
        if not declared or edit["instance"] not in evidence["match"]:
            unbound.append(item["edit_id"])
        upstream = upstreams[developments[item["development"]]["upstream"]]
        rows.append({"edit_id": item["edit_id"], "instance": edit["instance"], "instance_false": edit["instance_false"],
                     "commit": upstream["commit"], "toolchain": upstream["toolchain"], "chain": manifest["mutation"]["chain"],
                     "sed": edit["sed"], "evidence_file": evidence["file"], "evidence_match": evidence["match"],
                     "evidence_sha256": digest((errata / evidence["file"]).read_bytes()),
                     "witness_sha256": digest((errata / item["witness_file"]).read_bytes())})
    positive = sorted(row["edit_id"] for row in rows if not row["instance_false"])
    seen = [len(rows), len(rows) - len(positive), positive]
    run.check("inventory.witnesses", seen == [WANT["witnesses"], WANT["negations"], WANT["reproofs"]],
              "65 witnesses: 60 negations and the five named re-proofs", [65, 60, WANT["reproofs"]], seen)
    run.check("inventory.naming-helpers", len(naming) == WANT["naming_helpers"], "witnesses that name a helper, qualified or through `open`",
              WANT["naming_helpers"], {"all": len(naming), **Counter(row["how"] for row in naming)})
    run.check("inventory.binding", not unbound, "every target instance is a theorem declared in the development's helper module, "
              "so all 65 need that module", [], unbound)
    run.facts["naming_helpers"] = naming
    out = run.evidence / "witness-spec.json"
    code, _ = run.cmd("export-spec", ["uv", "run", "--locked", "python", "scripts/replay_witnesses.py", "spec", "--out", out], errata)
    if code != 0 or not out.is_file():
        run.check("specification.export", "INCONCLUSIVE", "the specification was not exported", 0, code)
        return
    spec = json.loads(out.read_text())
    seen = [spec["witness_count"], spec["falsification_count"], spec["preservation_count"], len(spec["witnesses"])]
    run.check("specification.export", seen == [65, 60, 5, 65], "the exported counts", [65, 60, 5, 65], seen)
    theirs = {row["edit_id"]: row for row in spec["witnesses"]}
    differ = sorted({row["edit_id"] for row in rows if any(theirs.get(row["edit_id"], {}).get(key) != value for key, value in row.items())})
    run.check("specification.content", not differ and len(theirs) == len(rows), "every exported row equals the one we build from the "
              f"frozen data, in {len(rows[0])} fields", [], differ)
    run.cmd("errata-verify", ["uv", "run", "--locked", "errata", "verify"], errata)


def provision(run: Run) -> Path | None:
    pin, limit = REG["development"], REG["resources"]["provision_timeout_seconds"]
    root = run.ws / "up"
    project = root / pin["workspace"]
    project.mkdir(parents=True)
    steps: list[tuple[str, list[str | Path], Path]] = [
        ("up-init", ["git", "init", "--quiet"], project),
        ("up-remote", ["git", "remote", "add", "origin", pin["repository"]], project),
        ("up-sparse", ["git", "sparse-checkout", "set", *SPARSE], project),
        ("up-fetch", ["git", "fetch", "--quiet", "--depth", "1", "--filter=blob:none", "origin", pin["commit"]], project),
        ("up-checkout", ["git", "checkout", "--quiet", "--detach", pin["commit"]], project)]
    for name, argv, cwd in steps:
        if run.cmd(name, argv, cwd, limit)[0] != 0:
            run.check("replay.provision", "BLOCKED", f"{name} failed")
            return None
    lean = project / "lean"
    model = lean / (pin["module"].replace(".", "/") + ".lean")
    imports = [line.split()[-1] for line in model.read_text().splitlines() if line.startswith("import Mathlib")]
    for name, argv in (("mathlib-cache", ["lake", "exe", "cache", "get", *imports]), ("build-model", ["lake", "build", pin["module"]])):
        if run.cmd(name, list(argv), lean, limit)[0] != 0:
            run.check("replay.provision", "BLOCKED", f"{name} failed")
            return None
    head = run.cmd("up-head", ["git", "rev-parse", "HEAD"], project)[1].decode().strip()
    dirty = run.cmd("up-status", ["git", "status", "--porcelain"], project)[1].decode().splitlines()
    toolchain = (lean / "lean-toolchain").read_text().strip()
    version = run.cmd("lean-version", ["lake", "env", "lean", "--version"], lean)[1].decode().strip()
    run.facts["lean"] = version
    run.check("replay.provision", [head, toolchain, dirty] == [pin["commit"], pin["toolchain"], []],
              "the pinned upstream commit, clean, with its own toolchain and cached Mathlib for the target's imports",
              [pin["commit"], pin["toolchain"], []], [head, toolchain, dirty])
    return root


def replay(run: Run) -> None:
    root = provision(run)
    if root is None:
        return
    out = run.evidence / "receipt.json"
    code, _ = run.cmd("replay", ["uv", "run", "--locked", "python", "scripts/replay_witnesses.py", "run", "--upstream-root", root, "--item",
                                 WANT["item"], "--include-controls", "--negative-tests", "--out-json", out], run.ws / "errata",
                      REG["resources"]["replay_timeout_seconds"])
    if not out.is_file():
        run.check("replay.command", "INCONCLUSIVE", "the replay left no receipt", 0, code)
        return
    receipt = json.loads(out.read_text())
    run.check("replay.command", code == 0 and receipt["ok"], "the recommended command", 0, code)
    [witness] = receipt["witness_results"]
    seen = [witness["edit_id"], witness["instance"], witness["instance_false"], witness["status"], witness["detail"]]
    want = [WANT["item"], WANT["instance"], True, "pass", "kernel-verified"]
    run.check("replay.witness", seen == want and set(witness["axioms"]) <= set(WANT["axioms_allowed"]) and
              WANT["instance"] in witness["evidence_killed_instances"], "the negation is kernel-accepted, has the target type and uses "
              "standard axioms; the target instance fails under the edit", want, {"result": seen, "axioms": witness["axioms"],
                                                                               "failing_instances": witness["evidence_killed_instances"]})
    controls = [[row["development"], row["status"], row["checked_instances"]] for row in receipt["control_results"]]
    want_control = [[WANT["control"], "pass", WANT["control_instances"]]]
    run.check("replay.control", controls == want_control, "the unedited development passes all its instances", want_control, controls)
    details = {row["name"]: row for row in receipt["negative_results"]}
    run.check("replay.negative-inventory", details.keys() == WANT["negative_tests"].keys(), "the seven negative tests",
              sorted(WANT["negative_tests"]), sorted(details))
    for name, reason in WANT["negative_tests"].items():
        row = details.get(name, {"rejected_as_expected": None, "detail": "absent"})
        run.check(f"negative.{name}", "PASS" if row["rejected_as_expected"] and reason in row["detail"] else
                  "FAIL" if row["rejected_as_expected"] is False else "INCONCLUSIVE", "rejected for the registered reason", reason, row["detail"])


def main() -> int:
    ws = Path(sys.argv[1]).absolute()
    limits = REG["resources"]
    tmp = Path(tempfile.mkdtemp(prefix="rlt1c.", dir="/tmp"))
    memory = next(int(line.split()[1]) // 1024 for line in Path("/proc/meminfo").read_text().splitlines() if line.startswith("MemAvailable"))
    ws.mkdir(parents=True)
    free = shutil.disk_usage(ws).free >> 20
    short = [text for bad, text in ((free < limits["disk_mb"], f"disk: {free} MB free, {limits['disk_mb']} MB needed"),
                                    (memory < limits["memory_available_mb"], f"memory: {memory} MB available, {limits['memory_available_mb']} MB needed"),
                                    (len(str(tmp)) > limits["temporary_path_max"], f"temporary path too long: {tmp}")) if bad]
    if short:
        print("\n".join(f"[CANNOT START] {text}" for text in short), file=sys.stderr)
        return 2
    run = Run(ws, tmp)
    run.evidence.mkdir()
    started = time.time()
    release = dict(line.split("=", 1) for line in Path("/etc/os-release").read_text().splitlines() if "=" in line)
    run.facts["host"] = {"os": release.get("PRETTY_NAME", "?").strip('"'), "machine": platform.machine(), "cpus": os.cpu_count(),
                         "memory_available_mb": memory, "disk_free_mb": free, "temporary_path": str(tmp)}
    for name, stage in (("integrity", integrity), ("inventory", inventory), ("replay", replay)):
        print(f"\n== {name}", flush=True)
        try:
            if stage(run) is False:
                break
        except (AssertionError, KeyError, ValueError, OSError) as error:
            run.check(f"{name}.completed", "INCONCLUSIVE", f"the stage stopped: {type(error).__name__}: {error}")
    counts = Counter(row["status"] for row in run.checks)
    code = 1 if counts["FAIL"] else 0 if set(counts) == {"PASS"} else 3
    head = subprocess.run(["git", "-C", str(HERE), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    results = {"schema": "rlt-refuto-001c/results/1", "candidate_commit": head, "registration_sha256": digest((HERE / "registration.json").read_bytes()),
               "harness_sha256": digest(Path(__file__).read_bytes()), "started_utc": time.strftime("%FT%TZ", time.gmtime(started)),
               "seconds": round(time.time() - started), "exit": code, "counts": dict(counts),
               "resources": {"disk_used_mb": free - (shutil.disk_usage(ws).free >> 20),
                             "peak_memory_mb": max(row["peak_memory_mb"] for row in run.commands)},
               "facts": run.facts, "checks": run.checks, "commands": run.commands}
    (run.evidence / "results.json").write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n")
    lines = [f"{digest(path.read_bytes())}  {path.relative_to(run.evidence)}" for path in sorted(run.evidence.rglob("*")) if path.is_file()]
    (run.evidence / "RUN-MANIFEST.sha256").write_text("\n".join(lines) + "\n")
    print(f"\n{dict(counts)}  {results['seconds']}s  {results['resources']}")
    print(f"manifest sha256: {digest((run.evidence / 'RUN-MANIFEST.sha256').read_bytes())}\nexit {code}")
    return code


if __name__ == "__main__":
    sys.exit(main())
