#!/usr/bin/env python3
"""RLT-REFUTO-001B1 acceptance harness for the planted-audit release of Refuto.

Standard library only (Python 3.14). The command runner, sandbox and digests come from the sealed 001A harness, which
is imported unchanged. Start it with `accept.sh`, which first names missing tools and resources.

Exit status: 0 every required check is PASS; 1 a required check is FAIL; 3 no FAIL, but a required check is
UNSUPPORTED, TIMEOUT or INCONCLUSIVE; 2 the run could not start.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import time
import tomllib
import unittest
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

HARNESS: Path = Path(__file__).resolve().parent
HERE: Path = HARNESS.parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HARNESS), str(HERE.parent / "001a" / "harness")]

import classify  # noqa: E402
import rlt001a as core  # noqa: E402
from rlt001a import Command, Run, Status, git, sha256  # noqa: E402

REG: dict[str, Any] = json.loads((HERE / "registration.json").read_text())
core.REG = REG
PROBE: str = (HARNESS / "Statement.lean.txt").read_text()
REPO: Path = HERE.parents[2]


def _tree_pss_kb(root: int) -> int:
    """Proportional set size of a process tree: memory shared between processes is counted once in total."""
    parent: dict[int, int] = {}
    for entry in Path("/proc").iterdir():
        if entry.name.isdecimal():
            try:
                parent[int(entry.name)] = int((entry / "stat").read_text().rpartition(")")[2].split()[1])
            except (OSError, UnicodeDecodeError):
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
                run_unread.add(pid)
    return total


run_unread: set[int] = set()  # processes whose memory could not be read, so that a low figure can be recognised
core._tree_rss_kb = _tree_pss_kb


class CannotStart(Exception):
    """A missing tool or resource: exit 2, name it, and report nothing else (finding F-007)."""


@dataclass(frozen=True)
class Audit:
    """One planted audit: its run directory, the project, and what our own checks need to know about it."""
    name: str
    run: Path
    project: Path
    chain: Path
    packages: Path | None

    @property
    def goals(self) -> dict[str, str]:
        return dict(REG["goals"][self.name])

    @property
    def spec(self) -> dict[str, str]:
        return dict(REG["statements"][self.name])


def checkout(run: Run, revision: str) -> Path:
    return run.ws / "refuto" / revision


def cli(run: Run, *words: str | Path, revision: str = "pr4") -> list[str | Path]:
    return run.uv(checkout(run, revision), "refuto", *words)


def rows(path: Path) -> dict[str, dict[str, str]]:
    head, *body = [line.split("\t") for line in path.read_text().splitlines()]
    return {row[0]: dict(zip(head, row, strict=True)) for row in body}


def seconds(limit: int) -> str:
    return f"{limit}s"


# ---------------------------------------------------------------- stages


def host(run: Run) -> None:
    memory = {line.split(":")[0]: int(line.split()[1]) // 1024 for line in Path("/proc/meminfo").read_text().splitlines()
              if line.startswith(("MemTotal", "MemAvailable", "SwapTotal"))}
    release = dict(line.split("=", 1) for line in Path("/etc/os-release").read_text().splitlines() if "=" in line)
    run.facts["host"] = {"os": release.get("PRETTY_NAME", "?").strip('"'), "kernel": platform.release(),
                         "machine": platform.machine(), "cpus": os.cpu_count(), "memory_mb": memory, "uid": os.getuid()}
    run.facts["tools"] = {tool: subprocess.run([tool, "--version"], capture_output=True, text=True).stdout.splitlines()[0]
                          for tool in ("git", "uv", "bwrap")}
    if not run.toolchain.is_dir():
        archive = run.ws / "downloads" / "lean.tar.zst"
        if not core.fetch(REG["lean"]["archive"], REG["lean"]["archive_sha256"], archive):
            raise CannotStart("the official Lean archive does not match the registered digest")
        staging = run.toolchain.with_name(f"{run.toolchain.name}.rlt-staging")
        staging.mkdir(parents=True)
        with tarfile.open(archive, "r:zst") as tar:
            tar.extractall(staging, filter="tar")
        next(staging.iterdir()).replace(run.toolchain)
        staging.rmdir()
        archive.unlink()
    probe = run.ws / "probe"
    probe.mkdir()
    script = ("if (exec 3<>/dev/tcp/1.1.1.1/443) 2>/dev/null; then echo REACHED; else echo no-network; fi; "
              "if [ -e /home ] || [ -e /root ]; then echo HOME-VISIBLE; else echo no-home; fi; lean --version")
    got = run.cmd("sandbox-probe", run.sandbox(probe, "bash", "-c", script), run.ws, 60)
    seen = run.out().splitlines()
    if got.exit != 0 or seen[:2] != ["no-network", "no-home"]:
        raise CannotStart(f"bubblewrap cannot isolate a process here: {run.out(stream='stderr').strip() or seen}")
    run.check("host.sandbox", "isolation", True, "bubblewrap gives no network and no home directory", observed=seen[:2])
    run.check("host.lean", "identity", f"commit {REG['lean']['commit']}" in seen[-1],
              "Lean reports the registered release commit", expected=REG["lean"]["commit"], observed=seen[-1])


def harness(run: Run) -> None:
    suite = unittest.defaultTestLoader.loadTestsFromName("test_harness")
    with (run.evidence / "harness-tests.txt").open("w") as out:
        result = unittest.TextTestRunner(stream=out, verbosity=2).run(suite)
    run.check("harness.regressions", "execution", result.wasSuccessful() and result.testsRun == 6 and not result.skipped,
              "the F-001 and F-007 regression controls and the decision rules", expected=6, observed=result.testsRun)
    bad = [name for name, digest in REG["fixtures_sha256"].items() if sha256(HERE / name) != digest]
    run.check("harness.fixtures", "artifact-integrity", not bad, "fixtures match the registered digests", observed=bad)


def identity(run: Run) -> None:
    spec = REG["refuto"]
    first = checkout(run, "pr4")
    first.parent.mkdir()
    if run.cmd("clone-refuto", ["git", "clone", "--quiet", spec["fork"], first], run.ws, 600).exit != 0:
        run.check("identity.clone", "identity", "INCONCLUSIVE", "the fork could not be cloned")
        return
    fetched = run.cmd("fetch-upstream", ["git", "-C", first, "fetch", "--quiet", spec["upstream"],
                                         spec["revisions"]["pr5"]["commit"]], run.ws, 600)
    run.exits("identity.fetch", "provenance", fetched, 0, "upstream serves the registered revision")
    for name, pin in spec["revisions"].items():
        tree = git(first, "rev-parse", f"{pin['commit']}^{{tree}}")[1].decode().strip()
        run.check(f"identity.{name}", "identity", tree == pin["tree"], pin["role"], expected=pin["tree"], observed=tree)
    order = [spec["revisions"][name]["commit"] for name in ("baseline", "pr3", "pr4", "pr5")]
    line = all(git(first, "merge-base", "--is-ancestor", old, new)[0] == 0 for old, new in zip(order, order[1:], strict=False))
    run.check("identity.history", "provenance", line, "baseline, pr3, pr4 and pr5 are ancestors of one another in that order")
    changed = git(first, "diff", "--name-only", order[2], order[3])[1].decode().splitlines()
    run.check("identity.pr5-scope", "identity", changed == spec["pr5_only_changes"], "pr5 changes one test file and no source",
              expected=spec["pr5_only_changes"], observed=changed)
    run.facts["pr3_changes"] = git(first, "diff", "--name-only", order[0], order[1])[1].decode().splitlines()
    run.facts["pr4_changes"] = git(first, "diff", "--name-only", order[1], order[2])[1].decode().splitlines()
    main = git(first, "rev-parse", "origin/main")[1].decode().strip()
    run.check("identity.fork-main", "identity", main == spec["fork_main"], "the fork's main is unchanged",
              expected=spec["fork_main"], observed=main)
    remote = subprocess.run(["git", "ls-remote", spec["upstream"], "refs/heads/main"], capture_output=True, text=True,
                            env=run.env()).stdout.split()
    run.check("identity.upstream-main", "identity", "PASS" if remote[:1] == order[3:] else "INCONCLUSIVE",
              "upstream main is still pr5 (it may move on after registration)", required=False, expected=order[3],
              observed=remote[:1])
    added = git(REPO, "diff", "--name-status", REG["base_commit"], "HEAD")[1].decode().splitlines()
    outside = [row for row in added if not row.startswith("A\tresearch/rlt-refuto-001/001b1/")]
    run.check("identity.branch", "identity", bool(added) and not outside, "the branch only adds files under 001b1/", observed=outside)
    for name, digest in REG["sealed"].items():
        place = HERE.parent / name
        listed = (place / "MANIFEST.sha256").read_text().splitlines()
        bad = [row[66:] for row in listed if not (place / row[66:]).is_file() or sha256(place / row[66:]) != row[:64]]
        run.check(f"identity.sealed-{name}", "artifact-integrity", sha256(place / "MANIFEST.sha256") == digest and not bad,
                  "the accepted 001A evidence is unchanged", expected=digest, observed=bad)
    second = checkout(run, "pr5")
    run.cmd("clone-pr5", ["git", "clone", "--quiet", "--no-local", "--no-checkout", first, second], run.ws, 600)
    run.cmd("fetch-pr5", ["git", "-C", second, "fetch", "--quiet", spec["upstream"], order[3]], run.ws, 600)
    for name, commit in (("pr4", order[2]), ("pr5", order[3])):
        run.exits(f"identity.checkout-{name}", "identity", run.cmd(
            f"checkout-{name}", ["git", "-C", checkout(run, name), "checkout", "--quiet", "--detach", commit], run.ws), 0,
            f"{name} checked out in its own clone")
    errata = run.ws / "errata"
    run.cmd("clone-errata", ["git", "clone", "--quiet", REG["errata"]["fork"], errata], run.ws, 600)
    run.cmd("checkout-errata", ["git", "-C", errata, "checkout", "--quiet", "--detach", REG["errata"]["commit"]], run.ws)
    tree = git(errata, "rev-parse", "HEAD^{tree}")[1].decode().strip()
    run.check("identity.errata", "identity", tree == REG["errata"]["tree"], "the Errata baseline", expected=REG["errata"]["tree"],
              observed=tree)
    seen = [sha256(errata / REG["errata"][name]) for name in ("recipe", "reference")]
    want = [REG["errata"][f"{name}_sha256"] for name in ("recipe", "reference")]
    run.check("identity.errata-files", "provenance", seen == want, "the published recipe and frozen reference", expected=want,
              observed=seen)


def _failed(xml: Path) -> list[str]:
    cases = ElementTree.parse(xml).getroot().iter("testcase")
    return sorted(f"{case.get('classname')}::{case.get('name')}" for case in cases
                  if case.find("failure") is not None or case.find("error") is not None)


def _pytest(run: Run, revision: str, name: str, words: Sequence[str], timeout: int, **extra: str) -> tuple[Command, Path]:
    xml = run.evidence / "junit" / f"{name}.xml"
    xml.parent.mkdir(exist_ok=True)
    got = run.cmd(name, ["uv", "run", "--locked", "python", "-m", "pytest", "-q", "-rs", "-p", "no:cacheprovider",
                         f"--junitxml={xml}", *words], checkout(run, revision), timeout, **extra)
    return got, xml


def development(run: Run) -> None:
    known = REG["timing_test"]
    for revision in ("pr4", "pr5"):
        root = checkout(run, revision)
        for tool, argv, limit in (("sync", ["uv", "sync", "--locked"], 900),
                                  ("ruff", ["uv", "run", "--locked", "ruff", "check", "src", "tests"], 600),
                                  ("mypy", ["uv", "run", "--locked", "mypy"], 600), ("build", ["uv", "build"], 600)):
            run.exits(f"{revision}.{tool}", "execution", run.cmd(f"{revision}-{tool}", argv, root, limit), 0, tool)
        got, xml = _pytest(run, revision, f"{revision}-pytest", ["tests"], 1800, REFUTO_TEST_DIST="dist")
        failed = _failed(xml) if xml.is_file() else ["no report"]
        reruns: list[bool] = []
        if failed == [known["id"]]:
            reruns = [_pytest(run, revision, f"{revision}-rerun-{i}", [known["node"]], 120)[0].exit == 0
                      for i in range(known["reruns"])]
        counts = core._pytest_counts(xml) if xml.is_file() else {}
        run.check(f"{revision}.pytest", "execution", "TIMEOUT" if got.timed_out else
                  classify.suite_verdict(failed, known["id"], reruns, known["reruns"]),
                  "the default suite, under the registered rule for one timing test",
                  observed={"counts": counts, "failed_first": failed, "isolated_reruns_passed": sum(reruns)})
        got, xml = _pytest(run, revision, f"{revision}-wheel-lean", [
            "tests/install/test_wheel.py::test_the_installed_wheel_audits_and_replays_a_git_project[explicit]",
            "tests/install/test_wheel.py::test_the_installed_wheel_tests_the_minimal_fixture[recipe]"], 1800,
            REFUTO_TEST_DIST="dist", REFUTO_FUZZ_LEAN="1")
        counts = core._pytest_counts(xml) if xml.is_file() else {}
        run.check(f"{revision}.wheel-lean", "execution", "TIMEOUT" if got.timed_out else
                  got.exit == 0 and counts.get("passed") == 2, "both installed-wheel tests with real Lean",
                  expected={"passed": 2}, observed=counts)
    got, xml = _pytest(run, "pr4", "pr4-kernel-lean", ["-m", "lean", "tests/kernel"], 1800, REFUTO_FUZZ_LEAN="1")
    if run.exits("pr4.kernel-lean", "execution", got, 0, "the Lean-marked checker tests"):
        run.facts["pr4_kernel_lean"] = core._pytest_counts(xml)
    got, xml = _pytest(run, "pr4", "f001-codex", [f"--basetemp={run.ws / 'f001'}", REG["codex"]["test"]], 1800, REFUTO_FUZZ_LEAN="1")
    logs = [path.read_text() for path in sorted((run.ws / "f001").rglob("subjects/*.log"))]
    cause = classify.codex_cause(got.exit == 0, "\n".join(logs))
    lines = sorted({line.strip() for text in logs for line in text.splitlines() if "codex" in line})
    codex = shutil.which("codex")
    run.check("findings.F-001", "finding", "TIMEOUT" if got.timed_out else cause != "unexplained",
              f"the Codex-dependent upstream test: {cause}", observed={
                  "exit": got.exit, "cause": cause, "log": [line[:300] for line in lines[-2:]], "codex_on_path": codex is not None})


# ---------------------------------------------------------------- audits


def _parity(run: Run, name: str, defs: Path | None = None) -> Path:
    """A built copy of the control project. Refuto labels a project by its directory, so that is always `parity`."""
    project = run.ws / name / "parity"
    shutil.copytree(HERE / "fixtures" / "parity", project)
    if defs is not None:
        shutil.copy(defs, project / "Parity" / "Defs.lean")
    got = run.cmd(f"build-{name}", run.sandbox(project, "lake", "build"), run.ws)
    run.exits(f"{name}.build", "kernel-acceptance", got, 0, "the unedited project builds offline in the sandbox")
    return project


def _config(place: Path, recipe: Path, reference: str, *, steps: Sequence[str] = ("definitions", "statement")) -> None:
    shutil.copy(recipe, place)
    label = "seymour" if recipe.name == "seymour.toml" else "Reference"
    (place / f"{label}.lean").write_text(reference)
    (place / "audit.toml").write_text(
        f'[audit]\nsteps = {json.dumps(list(steps))}\n\n[planted]\nsample = "{recipe.name}"\n'
        f'reference = "{label}.lean"\nselection = "hand"\n')


def _audit(run: Run, name: str, project: Path, place: Path, limit: int, timeout: int, *extra: str) -> Command:
    return run.cmd(f"audit-{name}", cli(run, "audit", project, "--config", "audit.toml", "--run-dir", "run", "--max-total-time",
                                        seconds(limit), "--jobs", str(REG["budgets"]["jobs"]), *extra), place, timeout)


def _keep(run: Run, name: str, source: Path) -> None:
    """Copy the ledgers and every certificate of a run into the evidence."""
    wanted = ("planted.tsv", "planted.json", "separation.json", "bounds.json", "findings.tsv", "recheck.tsv", "gamma.json",
              "run-info.json", "summary.json")
    for path in sorted(source.rglob("*")):
        if path.is_file() and (path.name in wanted or path.parent.name == "findings"):
            target = run.evidence / "audits" / name / path.relative_to(source)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(path, target)


def _exhaustion(source: Path, sample: str, edit: str) -> dict[str, Any]:
    """How each claim's search ended, and whether any candidate was usable: what `undetected` leaves out."""
    fuzz = source / "definitions" / sample / "edits" / edit / "fuzz"
    if not (fuzz / "bounds.json").is_file():
        return {}
    summary = json.loads((fuzz / "summary.json").read_text())
    return {"claims": {row["target"].rpartition("/")[2]: {"ended": row["ended"], "candidates": row["candidates"]}
                       for row in json.loads((fuzz / "bounds.json").read_text())["targets"]},
            "checked": summary["checked"], "unelaborated": summary["unelaborated"], "unfinished": summary["unfinished"]}


def _definitions(source: Path, sample: str) -> dict[str, list[str]]:
    table = rows(source / "definitions" / sample / "planted.tsv")
    return {id: [row["status"], "" if row["claims"] == "-" else row["claims"], row["proof"]] for id, row in table.items()}


def _separations(source: Path, sample: str) -> dict[str, list[Any]]:
    report = json.loads((source / "statement" / "separate" / sample / "separation.json").read_text())
    return {edit["id"]: [edit["status"], sorted({s["claim"].rpartition("/")[2] for s in edit["separations"]})]
            for edit in report["records"]}


def _refuto_replay(run: Run, name: str, source: Path, id: str) -> None:
    """Replay in place, then from the second checkout with a copy of the run and an empty work directory."""
    jobs = str(REG["budgets"]["jobs"])
    got = run.cmd(f"replay-{name}", cli(run, "replay", source, "--jobs", jobs), source.parent, 3600)
    run.exits(f"{id}.replay", "certificate-validity", got, 0, "`refuto replay` in the same workspace")
    fresh = run.ws / f"fresh-{name}"
    shutil.copytree(source, fresh / "run", symlinks=True)
    got = run.cmd(f"fresh-replay-{name}", cli(run, "replay", fresh / "run", "--jobs", jobs, revision="pr5"), fresh, 3600,
                  REFUTO_STAGE0_WORK=str(fresh / "stage0"))
    run.exits(f"{id}.fresh-replay", "certificate-validity", got, 0,
              "`refuto replay` of a copy, from a second checkout (pr5) with its own environment and an empty work directory")


def control(run: Run) -> None:
    project = _parity(run, "control")
    place = project.parent
    files = HERE / "fixtures" / "planted"
    _config(place, files / "parity.toml", (files / "Reference.lean").read_text())
    run.check("control.config", "artifact-integrity", (place / "audit.toml").read_text().split() ==
              (files / "audit.toml").read_text().split(), "the audit configuration is the registered one")
    got = _audit(run, "control", project, place, REG["budgets"]["control_seconds_per_edit_and_step"], 1800)
    if not run.exits("control.audit", "execution", got, REG["control"]["exit"], "a planted audit with real Lean runs end to end"):
        return
    source = place / "run"
    _keep(run, "control", source)
    for step, seen in (("definitions", _definitions(source, "parity")), ("statement", _separations(source, "parity"))):
        want = REG["control"][step]
        for id in sorted(want.keys() | seen.keys()):
            run.check(f"control.{step}[{id}]", "coverage", seen.get(id) == want.get(id), "the registered outcome",
                      expected=want.get(id), observed=seen.get(id))
    report = json.loads((source / "statement" / "separate" / "parity" / "separation.json").read_text())
    run.check("control.identity", "coverage", report["identity_clean"] and set(report["controls"].values()) == {"clear"},
              "every claim is clear on the unedited definitions", observed=report["controls"])
    run.exits("control.result", "execution", run.cmd("result-control", cli(run, "result", source, "--json"), place),
              REG["control"]["result_exit"], "`refuto result`")
    shown = json.loads(run.out())
    run.check("findings.F-010", "finding", not [row for row in shown["rows"] if row["step"] == "definitions" and row["kind"] == "finding"],
              "`refuto result` lists separations but not the discrepancies that the definitions step certified", required=False,
              observed=sorted({f"{row['step']}/{row['kind']}" for row in shown["rows"]}))
    _refuto_replay(run, "control", source, "control")
    _own_checks(run, Audit("parity", source, project, Path("Parity/Defs.lean"), None),
                [edit for edit in REG["control"]["definitions"] if edit != "identity"])


def negative(run: Run) -> None:
    limit = REG["budgets"]["negative_control_seconds"]
    good = HERE / "fixtures" / "planted"
    recipe, reference = good / "parity.toml", (good / "Reference.lean").read_text()
    project = _parity(run, "false-reference")
    _config(project.parent, recipe, reference.replace("¬ Parity.IsEven 1 ", "Parity.IsEven 1 "))
    run.exits("negative.false-reference", "execution", _audit(run, "false-reference", project, project.parent, limit, 1200),
              REG["negative_controls"]["false-reference"]["exit"], "a reference that contradicts the original definitions is refused")
    _keep(run, "false-reference", project.parent / "run")

    odd = HERE / "fixtures" / "unusable-claim"
    project = _parity(run, "unusable-claim", odd / "Defs.lean")
    _config(project.parent, odd / "parity.toml", (odd / "Reference.lean").read_text())
    run.exits("negative.unusable-claim", "execution", _audit(run, "unusable-claim", project, project.parent, limit, 1200),
              REG["negative_controls"]["unusable-claim"]["exit"], "the statement step refuses a control claim that was never searched")
    _keep(run, "unusable-claim", project.parent / "run")
    (project.parent / "run").rename(project.parent / "run-both")
    _config(project.parent, odd / "parity.toml", (odd / "Reference.lean").read_text(), steps=["definitions"])
    run.exits("negative.unusable-claim-definitions", "execution",
              _audit(run, "unusable-claim-definitions", project, project.parent, limit, 1200),
              REG["negative_controls"]["unusable-claim-definitions-only"]["exit"], "the definitions step alone ends normally")
    _keep(run, "unusable-claim-definitions", project.parent / "run")
    _incomplete(run, project.parent / "run", "unusable-claim-definitions", ["accepts-odd"])
    label = _definitions(project.parent / "run", "parity")["accepts-odd"][0]
    ends = _exhaustion(project.parent / "run", "parity", "accepts-odd")
    run.check("findings.F-008", "finding", label == "undetected" and ends["claims"]["even_agrees"]["ended"] == "budget" and
              ends["unelaborated"] > 0, "an edit is labelled `undetected`, exit 0, although no candidate of the claim that "
              "would expose it could be elaborated; the table shows no sign of that", required=False,
              observed={"label": label, **ends})

    project = _parity(run, "minimal-budget")
    _config(project.parent, recipe, reference, steps=["definitions"])
    run.exits("negative.minimal-budget", "execution",
              _audit(run, "minimal-budget", project, project.parent, limit, 1200, "--iterations", "1"),
              REG["negative_controls"]["minimal-budget"]["exit"], "one iteration per edit ends normally")
    _keep(run, "minimal-budget", project.parent / "run")
    _incomplete(run, project.parent / "run", "minimal-budget", ["accepts-odd", "odd-only"])
    _tampering(run)


def _incomplete(run: Run, source: Path, name: str, edits: Sequence[str]) -> None:
    for edit, (label, claims, _) in _definitions(source, "parity").items():
        if edit in edits:
            status = classify.edit_status(edit, label, [], edits)
            assert status in ("PASS", "INCONCLUSIVE")
            run.check(f"negative.{name}[{edit}]", "coverage", "PASS" if status == "PASS" else "INCONCLUSIVE",
                      f"certified discrepancy: {claims}" if status == "PASS" else
                      f"the tool says `{label}`; an unfinished search shows nothing", required=False,
                      observed=_exhaustion(source, "parity", edit))


def _tampering(run: Run) -> None:
    """Each copy of the control run is changed in one way; replay must notice, and so must our own goal check."""
    source = run.ws / "control" / "run"
    edit = Path("definitions/parity/edits/accepts-odd/fuzz/findings")
    [name] = [row.split("\t")[1] for row in (source / edit.parent / "findings.tsv").read_text().splitlines()
              if row.startswith("Reference/even_agrees\t") and row.split("\t")[4] == "first"]
    want = REG["negative_controls"]["tampered"]

    def attempt(how: str, change: Callable[[Path], None]) -> Command:
        copy = run.ws / f"tampered-{how}"
        shutil.copytree(source, copy, symlinks=True)
        change(copy)
        return run.cmd(f"replay-tampered-{how}", cli(run, "replay", copy, "--jobs", str(REG["budgets"]["jobs"])), run.ws, 1200)

    def rewrite(how: classify.Tamper) -> Callable[[Path], None]:
        def change(copy: Path) -> None:
            path = copy / edit / f"{name}.lean"
            path.write_text(classify.tampered(path.read_text(), how))
        return change

    def hide(copy: Path) -> None:
        table = copy / "definitions" / "parity" / "planted.tsv"
        table.write_text(table.read_text().replace("detected\teven_agrees,one_is_odd\t", "undetected\t-\t", 1))

    for how, change in (("certificate-deleted", lambda copy: (copy / edit / f"{name}.lean").unlink()),
                        ("certificate-sorry", rewrite("sorry")), ("certificate-extra-axiom", rewrite("extra-axiom")),
                        ("row-hidden", hide)):
        run.exits(f"negative.tampered[{how}]", "certificate-validity", attempt(how, change), want[how], "`refuto replay` rejects it")
    got = attempt("weakened-goal", rewrite("weakened"))
    run.check("findings.F-009", "finding", got.exit == 0, "`refuto replay` accepts a certificate whose statement was replaced "
              "by `True`: it checks the name, the axioms and the ledgers, not the claim", required=False, observed=f"exit {got.exit}")
    project = run.ws / "control" / "own" / "accepts-odd"
    text = (run.ws / "tampered-weakened-goal" / edit / f"{name}.lean").read_text()
    kernel, goal = _certificate(run, project, None, text, REG["goals"]["parity"]["even_agrees"], "weakened")
    run.check("negative.weakened-goal", "goal-correspondence", kernel and not goal,
              "the kernel accepts the weakened theorem, and our goal check rejects it", expected=[True, False], observed=[kernel, goal])
    original = run.ws / "control" / "parity"
    keep = run.ws / "control-build-kept"
    shutil.copytree(original, keep, symlinks=True)
    defs = original / "Parity" / "Defs.lean"
    defs.write_text(f"{defs.read_text()}\ntheorem Parity.extra : True := trivial\n")
    run.cmd("build-changed-project", run.sandbox(original, "lake", "build"), run.ws)
    run.exits("negative.tampered[project-changed]", "provenance", attempt("project-changed", lambda copy: None),
              want["project-changed"], "`refuto replay` refuses a project whose build changed")
    shutil.rmtree(original)
    keep.rename(original)


# ---------------------------------------------------------------- our own checks, with no Refuto code


def _probe(run: Run, name: str, project: Path, packages: Path | None, spec: dict[str, str], *, compiled: bool) -> Any:
    """The statement as elaborated in this build: the compiled theorem, or its registered text restated with `sorry`."""
    module, theorem, extra = spec["module"], spec["theorem"], ""
    if not compiled:
        module, theorem = spec["chain"], f"{spec['namespace']}RltRestated"
        extra = f"\ntheorem {theorem} {spec['binders']} : {spec['body']} := sorry\n"
    text = f"import Lean\nimport {module}\n{PROBE}{extra}\nrlt_statement \"{spec['namespace']}\" {theorem}\n"
    got, seen = core._lean_file(run, name, project, text, packages)
    return classify.statement(seen) if got.exit == 0 else None


def _certificate(run: Run, project: Path, packages: Path | None, text: str, goal: str, name: str) -> tuple[bool, bool]:
    """(plain Lean accepts the file under the standard axioms, its theorem proves the hand-written goal)."""
    got, seen = core._lean_file(run, f"certificate-{name}", project, text, packages)
    accepted = [line.removeprefix(core.MARK).split("\t") for line in seen.splitlines() if line.startswith(core.MARK)]
    if got.exit != 0 or len(accepted) != 1 or accepted[0][1] != "true":
        return False, False
    theorem = accepted[0][0]
    axioms = [line for line in seen.splitlines() if line.startswith(f"'{theorem}' ")]
    kernel = len(axioms) == 1 and _standard(axioms[0])
    got, seen = core._lean_file(run, f"goal-{name}", project,
                                f"{text}\n\ntheorem Rlt.goal : {goal} := @{theorem}\n#print axioms Rlt.goal\n", packages)
    bound = [line for line in seen.splitlines() if line.startswith("'Rlt.goal' ")]
    return kernel, got.exit == 0 and len(bound) == 1 and _standard(bound[0])


def _standard(line: str) -> bool:
    return line.endswith("does not depend on any axioms") or set(
        line.partition("[")[2].rstrip("]").split(", ")) <= core.STANDARD_AXIOMS


def _own_checks(run: Run, audit: Audit, edits: Sequence[str]) -> None:
    """Per edit: statement preservation, proof rebuild and every certificate, each reported on its own."""
    spec, sample = audit.spec, audit.name
    recipe = {edit["id"]: edit["sed"] for edit in
              tomllib.loads((audit.run.parent / f"{sample}.toml").read_text())["mutation"]["edit"]}
    own = audit.run.parent / "own"
    own.mkdir()
    original = own / "original"
    _copy(audit.project, original, audit.packages)
    build = run.cmd(f"own-build-{sample}-original", run.sandbox(original, "lake", "build", spec["module"], packages=audit.packages),
                    own, 1800)
    before = _probe(run, f"statement-{sample}-original", original, audit.packages, spec, compiled=True)
    restated = _probe(run, f"restated-{sample}-original", original, audit.packages, spec, compiled=False)
    if not run.check(f"{sample}.statement[original]", "goal-correspondence", build.exit == 0 and before is not None and
                     before == restated, "the registered statement is the compiled theorem's own"):
        return
    assert before is not None
    table, outcomes = _definitions(audit.run, sample), {}
    count = Counter[str]()
    for edit in edits:
        project = own / edit
        _copy(audit.project, project, audit.packages)
        path = project / audit.chain
        old = path.read_text()
        path.write_text(subprocess.run(["sed", "--sandbox", recipe[edit]], input=old, capture_output=True, text=True,
                                       check=True).stdout)
        if path.read_text() == old:
            outcomes[edit] = {"statement": "no edit", "meaning_moved": [], "proof": "no edit"}
            run.check(f"{sample}.unchanged[{edit}]", "artifact-integrity", table[edit][0] == "invalid",
                      "the edit changes nothing, and Refuto says so", observed=table[edit][0])
            shutil.rmtree(project)
            continue
        chain = run.cmd(f"own-chain-{sample}-{edit}", run.sandbox(project, "lake", "build", spec["chain"], packages=audit.packages), own, 900)
        after = _probe(run, f"restated-{sample}-{edit}", project, audit.packages, spec, compiled=False) if chain.exit == 0 else None
        text = "unavailable" if after is None else "same" if after[0] == before[0] else "changed"
        proof = run.cmd(f"own-proof-{sample}-{edit}", run.sandbox(project, "lake", "build", spec["module"], packages=audit.packages), own, 1800)
        rebuilt = "timeout" if proof.timed_out else "yes" if proof.exit == 0 else "no"
        if rebuilt == "yes" and after != _probe(run, f"statement-{sample}-{edit}", project, audit.packages, spec, compiled=True):
            text = "changed"
        moved = [] if after is None else classify.moved(before[1], after[1])
        outcomes[edit] = {"statement": text, "meaning_moved": moved, "proof": rebuilt,
                          "failed": [line[2:] for line in run.out().splitlines() if line.startswith("- ")] if rebuilt == "no" else []}
        label = table[edit]
        if label[0] in ("detected", "undetected"):
            run.check(f"{sample}.statement[{edit}]", "goal-correspondence", text != "unavailable" and bool(moved),
                      f"determined: the statement's expression is {text}; at least one definition it reaches has changed",
                      observed={"statement": text, "changed definitions": moved})
            run.check(f"{sample}.statement-preserved[{edit}]", "goal-correspondence", text == "same",
                      "the same expression as the original theorem's statement" if text == "same" else
                      "the same source text elaborates to another expression under this edit", required=False, observed=text)
            run.check(f"{sample}.proof[{edit}]", "kernel-acceptance", "TIMEOUT" if proof.timed_out else
                      label[2].partition(":")[0] == rebuilt,
                      f"our rebuild agrees with Refuto: the original proof {'survives' if rebuilt == 'yes' else 'stops compiling'}"
                      + ("" if rebuilt == "yes" else "; this refutes nothing"), expected=label[2], observed=rebuilt)
        else:
            run.check(f"{sample}.rejected[{edit}]", "coverage", rebuilt == "yes" if label[0] == "duplicate" else text == "unavailable",
                      f"Refuto rejects the edit as {label[0]}, and our build agrees", required=label[0] != "duplicate",
                      observed=outcomes[edit])
        count.update(_own_certificates(run, audit, edit, project, original))
    run.facts[f"{sample}_mutations"] = outcomes
    generated = len({(path.relative_to(audit.run).parts[-4], path.name) for path in audit.run.rglob("fuzz/findings/*.lean")})
    run.facts[f"{sample}_certificates"] = {"generated": generated, **count}
    run.check(f"{sample}.certificates", "coverage", 0 < generated == count["checked"] == count["all-pass"],
              "every generated certificate was checked and passed kernel, goal and discrimination checks", expected=generated,
              observed=dict(count))


def _own_certificates(run: Run, audit: Audit, edit: str, project: Path, original: Path) -> Counter[str]:
    count = Counter[str]()
    found: dict[str, tuple[str, str]] = {}
    for fuzz in (audit.run / "definitions" / audit.name / "edits" / edit / "fuzz",
                 audit.run / "statement" / "separate" / audit.name / "edits" / edit / "fuzz"):
        if (fuzz / "findings.tsv").is_file():
            for line in (fuzz / "findings.tsv").read_text().splitlines():
                claim, key = line.split("\t")[:2]
                text = (fuzz / "findings" / f"{key}.lean").read_text()
                if key in found and found[key][1] != text:
                    count["differs-between-steps"] += 1
                found[key] = (claim.rpartition("/")[2], text)
    for key, (claim, text) in found.items():
        label = f"{audit.name}/{edit}/{claim}/{key[:12]}"
        kernel, goal = _certificate(run, project, audit.packages, text, audit.goals[claim], edit)
        got, seen = core._lean_file(run, f"original-{edit}", original, text, audit.packages)
        distinct = got.exit == 1 and ("refuto: not refuted" in seen or "[sorryAx]" in seen)  # it fails as a proof, not to load
        run.check(f"certificate.kernel[{label}]", "kernel-acceptance", kernel, "plain Lean accepts it under the standard axioms")
        run.check(f"certificate.goal[{label}]", "goal-correspondence", goal, "it proves the hand-written goal",
                  expected=audit.goals[claim])
        run.check(f"certificate.discriminates[{label}]", "certificate-validity", distinct,
                  "the same proof is rejected against the unedited definitions")
        count["checked"] += 1
        count["all-pass"] += kernel and goal and distinct
    return count


def _copy(project: Path, target: Path, packages: Path | None) -> None:
    shutil.copytree(project, target, ignore=shutil.ignore_patterns(".lake"))
    if packages is not None:
        (target / ".lake" / "packages").mkdir(parents=True)


def calibration(run: Run) -> None:
    spec, pin = REG["calibration"], REG["development"]
    source = core._upstream(run, pin)
    place = run.ws / "calibration"
    project = place / "openai-math"
    project.mkdir(parents=True)
    archive = subprocess.run(["git", "-C", str(source), "archive", pin["commit"], "lean/OAI/Combinatorics/SecondNeighborhood",
                              "lean/ComparatorChallenges/SeymourSecondNeighborhood.lean", "lean/lean-toolchain",
                              "lean/ComparatorChallenges/SeymourSecondNeighborhood.json"], capture_output=True, check=True, env=run.env())
    subprocess.run(["tar", "-x", "--strip-components=1", "-C", str(project)], input=archive.stdout, check=True)
    for name in ("lakefile.toml", "lake-manifest.json"):
        shutil.copy(HERE / "calibration" / name, project / name)
    modules = sorted({line.split()[-1] for path in project.rglob("*.lean") for line in path.read_text().splitlines()
                      if line.startswith("import Mathlib")})
    got = run.cmd("mathlib-slice", [run.toolchain / "bin" / "lake", "exe", "cache", "get", *modules], project, 1800,
                  PATH=f"{run.toolchain / 'bin'}:{os.environ['PATH']}")
    if not run.exits("calibration.slice", "execution", got, 0, f"cached Mathlib for the {len(modules)} direct imports only"):
        return
    got = run.cmd("calibration-build", run.sandbox(project, "lake", "build", REG["statements"]["seymour"]["module"],
                                                   "ComparatorChallenges.SeymourSecondNeighborhood"), place, 1800)
    if not run.exits("calibration.build", "kernel-acceptance", got, 0, "the unedited development builds offline"):
        return
    data = run.ws / "errata"
    _config(place, data / REG["errata"]["recipe"], (data / REG["errata"]["reference"]).read_text())
    same = [sha256(place / name) for name in ("seymour.toml", "seymour.lean")]
    run.check("calibration.verbatim", "provenance", same == [REG["errata"]["recipe_sha256"], REG["errata"]["reference_sha256"]],
              "the recipe and the frozen reference are used byte for byte", observed=same)
    started = time.monotonic()
    got = _audit(run, "calibration", project, place, REG["budgets"]["calibration_seconds_per_edit_and_step"], 7200)
    run.facts["calibration_seconds"] = round(time.monotonic() - started)
    if not run.exits("calibration.audit", "execution", got, spec["exit"], "the published workflow ends normally on Errata `seymour`"):
        return
    source = place / "run"
    _keep(run, "calibration", source)
    table, separations = _definitions(source, "seymour"), _separations(source, "seymour")
    run.check("calibration.rows", "coverage", sorted(table) == sorted(["identity", *spec["edits"]]), "one row per hand edit",
              observed=sorted(table))
    run.check("calibration.identity", "coverage", table["identity"][0] == "undetected" and table["identity"][2] == spec["identity_proof"],
              "the unedited development raises nothing and its proof compiles", observed=table["identity"])
    for edit in spec["edits"]:
        label, claims, proof = table[edit]
        status: Status = classify.edit_status(edit, label, spec["must_be_undetected"], spec["discrepancies"])  # type: ignore[assignment]
        equivalent = edit in spec["must_be_undetected"]
        run.check(f"calibration.definitions[{edit}]", "coverage", status,
                  "an equivalent edit; no false alarm within the budget" if equivalent and status == "PASS" else
                  f"certified discrepancy: {claims}" if status == "PASS" else
                  f"`{label}`: the search ended without a certificate, which shows nothing", required=equivalent,
                  observed={"label": label, "claims": claims, "proof": proof, **_exhaustion(source, "seymour", edit)})
        state, hits = separations[edit]
        run.check(f"calibration.separation[{edit}]", "coverage", "PASS" if hits else "UNSUPPORTED" if state == "not-surviving"
                  else "INCONCLUSIVE", "separated" if hits else "the edit breaks the original proof, so the statement step has "
                  "nothing to separate" if state == "not-surviving" else state, required=False, observed=[state, hits])
    found = [edit for edit in spec["discrepancies"] if table[edit][0] == "detected"]
    run.facts["calibration_detected"] = found
    run.check("calibration.detected", "coverage", len(found) >= spec["minimum_detected"],
              "at least one planted discrepancy is certified; this is not a detection rate", expected=spec["minimum_detected"],
              observed=found)
    _refuto_replay(run, "calibration", source, "calibration")
    _own_checks(run, Audit("seymour", source, project, Path("OAI/Combinatorics/SecondNeighborhood/Model.lean"),
                           project / ".lake" / "packages"), spec["edits"])


def untouched(run: Run) -> None:
    for name in ("pr4", "pr5"):
        root = checkout(run, name)
        if root.is_dir():
            state = git(root, "status", "--porcelain")[1].decode().splitlines()
            tree = git(root, "rev-parse", "HEAD^{tree}")[1].decode().strip()
            run.check(f"identity.untouched-{name}", "identity", not state and tree == REG["refuto"]["revisions"][name]["tree"],
                      "the checkout is unmodified after every stage", observed=state)


STAGES: dict[str, Callable[[Run], None]] = {
    "host": host, "harness": harness, "identity": identity, "development": development, "control": control,
    "negative": negative, "calibration": calibration, "untouched": untouched}


def seal(run: Run, stages: Sequence[str], started: float, free: int) -> int:
    required = [check for check in run.checks if check.required]
    status = 1 if any(c.status == "FAIL" for c in required) else 3 if any(c.status != "PASS" for c in required) else 0
    entries = {(info.st_dev, info.st_ino): info.st_blocks * 512 for path in run.ws.rglob("*") if (info := path.lstat())}
    head = git(REPO, "rev-parse", "HEAD")[1].decode().strip()
    dirty = git(REPO, "status", "--porcelain", "--", str(HERE))[1].decode().splitlines()
    results = {
        "schema": "rlt-refuto-001b1/results/1", "milestone": REG["milestone"], "candidate_commit": head,
        "candidate_modified": dirty, "registration_sha256": sha256(HERE / "registration.json"),
        "harness_sha256": {path.name: sha256(path) for path in sorted(HARNESS.iterdir()) if path.is_file()},
        "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)), "seconds": round(time.time() - started),
        "stages": list(stages), "exit": status,
        "counts": {"required": dict(Counter(c.status for c in required)),
                   "not_required": dict(Counter(c.status for c in run.checks if not c.required))},
        "resources": {"disk_free_before_mb": free, "disk_peak_mb": max(0, free - (run.least_free >> 20)),
                      "workspace_mb": sum(entries.values()) >> 20,
                      "peak_memory_mb": max((c.peak_rss_mb for c in run.commands), default=0),
                      "memory_method": "proportional set size of the command's process tree, sampled every 0.5 s; "
                                       "also in each command's peak_rss_mb field", "unreadable_processes": len(run_unread)},
        "facts": run.facts, "checks": [asdict(c) for c in run.checks], "commands": [asdict(c) for c in run.commands]}
    (run.evidence / "results.json").write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n")
    lines = [f"{sha256(path)}  {path.relative_to(run.evidence).as_posix()}" for path in sorted(run.evidence.rglob("*"))
             if path.is_file() and path.name != "RUN-MANIFEST.sha256"]
    (run.evidence / "RUN-MANIFEST.sha256").write_text("\n".join(lines) + "\n")
    print(f"\nrequired {results['counts']['required']}  other {results['counts']['not_required']}")
    for check in run.checks:
        if check.required and check.status != "PASS":
            print(f"  [{check.status}] {check.id}")
    print(f"peak memory {results['resources']['peak_memory_mb']} MB, peak disk {results['resources']['disk_peak_mb']} MB, {results['seconds']}s")
    print(f"evidence: {run.evidence}\nmanifest sha256: {sha256(run.evidence / 'RUN-MANIFEST.sha256')}\nexit {status}")
    return status


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("workspace", type=Path, help="a directory that does not exist yet")
    parser.add_argument("--stages", nargs="+", choices=STAGES, default=list(STAGES), help="run only these (for diagnosis)")
    options = parser.parse_args()
    ws: Path = options.workspace.absolute()
    if ws.exists():
        print(f"[CANNOT START] {ws} exists; give a fresh workspace", file=sys.stderr)
        return 2
    (ws / "evidence").mkdir(parents=True)
    (ws / "tmp").mkdir()
    run = Run(ws, ws / "evidence")
    started, free = time.time(), shutil.disk_usage(ws).free >> 20
    for stage in options.stages:
        print(f"\n== {stage}", flush=True)
        try:
            STAGES[stage](run)
        except CannotStart as error:
            print(f"[CANNOT START] {error}", file=sys.stderr)
            return 2
        except (AssertionError, KeyError, ValueError, OSError, subprocess.SubprocessError) as error:
            run.check(f"{stage}.completed", "execution", "INCONCLUSIVE", f"the stage stopped: {type(error).__name__}: {error}")
    return seal(run, options.stages, started, free)


if __name__ == "__main__":
    sys.exit(main())
