#!/usr/bin/env python3
"""RLT-REFUTO-001B2 acceptance harness: post-fix verification of F-009 in Refuto's replay.

Standard library only (Python 3.14). The command runner and sandbox come from the sealed 001A harness, and the
regression stages from the sealed 001B1 harness; both are imported unchanged. Start it with `accept.sh`, which first
names missing tools and resources.

Exit status: 0 every required check is PASS; 1 a required check is FAIL; 3 no FAIL, but a required check is
UNSUPPORTED, TIMEOUT or INCONCLUSIVE; 2 the run could not start.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import tomllib
import unittest
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

HARNESS: Path = Path(__file__).resolve().parent
HERE: Path = HARNESS.parent
B1: Path = HERE.parent / "001b1"
sys.dont_write_bytecode = True
sys.path[:0] = [str(HARNESS), str(B1 / "harness")]

import decide  # noqa: E402
import forge  # noqa: E402
import rlt001b1 as b1  # noqa: E402
from rlt001a import Run, Status, git, sha256  # noqa: E402

REG: dict[str, Any] = json.loads((HERE / "registration.json").read_text())
AMENDED: dict[str, Any] = json.loads((HERE / "amendment-001.json").read_text())
REPO: Path = HERE.parents[2]
REVISIONS: tuple[str, str] = ("affected", "corrected")
MODULE: str = "RltCertificate"


@dataclass(frozen=True)
class Own:
    """What our own processes say about the module compiled from one certificate; None where they reached no verdict."""
    kernel: bool | None
    goal: bool | None
    axioms: bool | None


def checkout(run: Run, revision: str) -> Path:
    return run.ws / "refuto" / revision


def refuto(run: Run, revision: str, *words: str | Path) -> list[str | Path]:
    return run.uv(checkout(run, revision), "refuto", *words)


def saved(run: Run, name: str) -> Path:
    """The run directory that the affected revision wrote; every case changes a copy of it."""
    return run.ws / "runs" / name / "run"


def said(run: Run) -> str:
    return f"{run.out()}\n{run.out(stream='stderr')}"


# ---------------------------------------------------------------- stages


def harness(run: Run) -> None:
    suite = unittest.defaultTestLoader.loadTestsFromName("test_b2")
    with (run.evidence / "harness-tests.txt").open("w") as out:
        result = unittest.TextTestRunner(stream=out, verbosity=2).run(suite)
    run.check("harness.controls", "execution", result.wasSuccessful() and result.testsRun == 7 and not result.skipped,
              "the controls for outcomes, forgeries, comparison and start-up", expected=7, observed=result.testsRun)
    bad = [name for name, digest in REG["fixtures_sha256"].items() if sha256(HERE / name) != digest]
    run.check("harness.fixtures", "artifact-integrity", not bad, "fixtures match the registered digests", observed=bad)


def identity(run: Run) -> None:
    spec, pins = REG["refuto"], REG["refuto"]["revisions"]
    first = checkout(run, "corrected")
    first.parent.mkdir()
    if run.cmd("clone-refuto", ["git", "clone", "--quiet", spec["fork"], first], run.ws, 600).exit != 0:
        run.check("identity.clone", "identity", "INCONCLUSIVE", "the fork could not be cloned")
        return
    run.exits("identity.fetch", "provenance", run.cmd("fetch-upstream", [
        "git", "-C", first, "fetch", "--quiet", spec["upstream"], pins["corrected"]["commit"]], run.ws, 600), 0,
        "upstream serves the corrected revision")
    for name, pin in pins.items():
        tree = git(first, "rev-parse", f"{pin['commit']}^{{tree}}")[1].decode().strip()
        run.check(f"identity.{name}", "identity", tree == pin["tree"], pin["role"], expected=pin["tree"], observed=tree)
    parent = git(first, "rev-parse", f"{pins['corrected']['commit']}^")[1].decode().strip()
    run.check("identity.history", "provenance", parent == pins["affected"]["commit"],
              "the correction is the one commit after the affected revision", expected=pins["affected"]["commit"], observed=parent)
    run.facts["pr7_changes"] = git(first, "diff", "--name-only", pins["affected"]["commit"],
                                   pins["corrected"]["commit"])[1].decode().splitlines()
    main = git(first, "rev-parse", "origin/main")[1].decode().strip()
    run.check("identity.fork-main", "identity", main == spec["fork_main"], "the fork's main is unchanged",
              expected=spec["fork_main"], observed=main)
    remote = subprocess.run(["git", "ls-remote", spec["upstream"], "refs/heads/main"], capture_output=True, text=True,
                            env=run.env()).stdout.split()
    run.check("identity.upstream-main", "identity", "PASS" if remote[:1] == [pins["corrected"]["commit"]] else "INCONCLUSIVE",
              "upstream main is still the corrected revision (it may move on)", required=False, observed=remote[:1])
    added = git(REPO, "diff", "--name-status", REG["base_commit"], "HEAD")[1].decode().splitlines()
    outside = [row for row in added if not row.startswith("A\tresearch/rlt-refuto-001/001b2/")]
    run.check("identity.branch", "identity", bool(added) and not outside, "the branch only adds files under 001b2/", observed=outside)
    for name, digest in REG["sealed"].items():
        place = HERE.parent / name
        listed = (place / "MANIFEST.sha256").read_text().splitlines()
        bad = [row[66:] for row in listed if not (place / row[66:]).is_file() or sha256(place / row[66:]) != row[:64]]
        run.check(f"identity.sealed-{name}", "artifact-integrity", sha256(place / "MANIFEST.sha256") == digest and not bad,
                  "the accepted evidence is unchanged", expected=digest, observed=bad)
    script = sha256(REPO / REG["reproducer"]["path"])
    run.check("identity.reproducer", "artifact-integrity", script == REG["reproducer"]["sha256"],
              "the original script, as given to the maintainer", expected=REG["reproducer"]["sha256"], observed=script)
    places = [("affected", checkout(run, "affected"), "affected"), ("corrected", first, "corrected"),
              ("pr4", run.ws / "b1" / "refuto" / "pr4", "corrected"), ("pr5", run.ws / "b1" / "refuto" / "pr5", "corrected")]
    for name, place, revision in places:
        commit = pins[revision]["commit"]
        if place != first:
            place.parent.mkdir(parents=True, exist_ok=True)
            run.cmd(f"clone-{name}", ["git", "clone", "--quiet", "--no-local", "--no-checkout", first, place], run.ws, 600)
            run.cmd(f"fetch-{name}", ["git", "-C", place, "fetch", "--quiet", spec["upstream"], commit], run.ws, 600)
        run.exits(f"identity.checkout-{name}", "identity", run.cmd(f"checkout-{name}", [
            "git", "-C", place, "checkout", "--quiet", "--detach", commit], run.ws), 0, f"{revision} in its own clone")
    for name in REVISIONS:
        run.exits(f"identity.install-{name}", "execution", run.cmd(
            f"sync-{name}", ["uv", "sync", "--locked"], checkout(run, name), 900), 0, "installed from its own lock file")
    errata = run.ws / "b1" / "errata"
    pin = b1.REG["errata"]
    run.cmd("clone-errata", ["git", "clone", "--quiet", pin["fork"], errata], run.ws, 600)
    run.cmd("checkout-errata", ["git", "-C", errata, "checkout", "--quiet", "--detach", pin["commit"]], run.ws)
    tree = git(errata, "rev-parse", "HEAD^{tree}")[1].decode().strip()
    run.check("identity.errata", "identity", tree == pin["tree"], "the Errata baseline of 001B1", expected=pin["tree"], observed=tree)


def reproducer(run: Run) -> None:
    """H1: the original script unchanged, then the altered run replayed once more, outside the script."""
    spec, matrix = REG["reproducer"], {}
    path = f"{run.toolchain / 'bin'}:{os.environ['PATH']}"
    for revision in REVISIONS:
        place = run.ws / "reproducer" / revision
        got = run.cmd(f"script-{revision}", ["bash", REPO / spec["path"], checkout(run, revision), place], run.ws, 1200, PATH=path)
        output = said(run)
        seen = decide.script_replays(run.out())
        run.exits(f"reproducer.{revision}.script", "execution", got, spec["script_exit"], "the script itself ran to its end")
        for part, want in spec["replays"][revision].items():
            status = seen.get(part)
            outcome = decide.replay_outcome(status, output, spec["reason"]) if status is not None else "INCONCLUSIVE"
            run.check(f"reproducer.{revision}.{part}", "certificate-validity", _agrees(outcome, decide.expected(want)),
                      f"replay of the {part} run: {outcome}", expected=f"exit {want}", observed=f"exit {status}")
        direct = run.cmd(f"direct-{revision}", refuto(run, revision, "replay", "run"), place, 1200)
        run.exits(f"reproducer.{revision}.direct", "certificate-validity", direct, spec["replays"][revision]["altered"],
                  "the altered run again: this is the exit status of `refuto replay` itself")
        matrix[revision] = {"script": got.exit, **seen, "altered_again": direct.exit}
        _keep(run, f"reproducer-{revision}", place / "run")
    run.facts["reproducer"] = matrix


def _agrees(outcome: str, want: str) -> bool | Status:
    if outcome == want:
        return True
    return "TIMEOUT" if outcome == "TIMEOUT" else "INCONCLUSIVE" if outcome == "INCONCLUSIVE" else False


def _keep(run: Run, name: str, source: Path) -> None:
    wanted = ("planted.tsv", "planted.json", "separation.json", "findings.tsv", "recheck.tsv", "assignments.tsv", "report.json")
    for path in sorted(source.rglob("*")):
        if path.is_file() and (path.name in wanted or path.parent.name == "findings"):
            target = run.evidence / "runs" / name / path.relative_to(source)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(path, target)


def runs(run: Run) -> None:
    """H2: the affected revision writes the runs, and both revisions replay them."""
    limit, jobs = f"{REG['budgets']['search_seconds']}s", str(REG["budgets"]["jobs"])
    for step in ("definitions", "statement"):
        name = "planted-definitions" if step == "definitions" else "planted-separation"
        place = run.ws / "runs" / name
        shutil.copytree(B1 / "fixtures" / "parity", place / "parity")
        for file in ("parity.toml", "Reference.lean"):
            shutil.copy(HERE / "fixtures" / "planted" / file, place)
        (place / "audit.toml").write_text(f'[audit]\nsteps = ["{step}"]\n\n[planted]\nsample = "parity.toml"\n'
                                          'reference = "Reference.lean"\nselection = "hand"\n')
        run.exits(f"runs.{name}.build", "kernel-acceptance", run.cmd(
            f"build-{name}", run.sandbox(place / "parity", "lake", "build"), run.ws), 0, "the project builds offline")
        run.exits(f"runs.{name}.audit", "execution", run.cmd(f"audit-{name}", refuto(
            run, "affected", "audit", "parity", "--config", "audit.toml", "--run-dir", "run", "--max-total-time", limit,
            "--jobs", jobs), place, 1200), 0, "the affected revision finishes the planted audit")
    place = run.ws / "runs" / "project"
    shutil.copytree(HERE / "fixtures" / "project", place / "thirds")
    for path in sorted((HERE / "fixtures" / "project-inputs").iterdir()):
        shutil.copy(path, place)
    run.exits("runs.project.build", "kernel-acceptance", run.cmd(
        "build-project", run.sandbox(place / "thirds", "lake", "build"), run.ws), 0, "the project builds offline")
    targets = [word for name in ("Solution:Thirds.main", "Solution:Thirds.zero", "Open:Thirds.square_small")
               for word in ("--target", f"Thirds.{name}")]
    run.exits("runs.project.audit", "execution", run.cmd("audit-project", refuto(
        run, "affected", "test", "thirds", *targets, "--reference", "references.json", "--edits", "thirds.toml",
        "--run-dir", "run", "-t", limit, "--jobs", jobs), place, 1200), 1, "the project audit ends with blocking findings")
    for name in ("planted-definitions", "planted-separation", "project"):
        _keep(run, name, saved(run, name))
        for revision in REVISIONS:
            case = _copy(run, name, f"untouched-{revision}")
            _replayed(run, f"runs.{name}.{revision}", revision, case, 0, None, "the untouched run is accepted")
            if revision == "corrected":
                found = [row.partition("\t")[2] for path in case.rglob("assignments.tsv") for row in path.read_text().splitlines()]
                run.check(f"runs.{name}.assignments", "certificate-validity", bool(found) and set(found) == {"rebuilt"},
                          "every certificate equals the candidate rebuilt from its recorded assignment", observed=dict(Counter(found)))


def _copy(run: Run, name: str, case: str) -> Path:
    place = run.ws / "cases" / f"{len(run.commands):03d}-{name}-{case}" / "run"
    shutil.copytree(saved(run, name), place, symlinks=True)
    return place


def _digest(place: Path) -> str:
    """One digest over every file of a run directory, so that both revisions can be shown to read the same bytes."""
    listing = "\n".join(f"{sha256(path)}  {path.relative_to(place).as_posix()}" for path in sorted(place.rglob("*"))
                        if path.is_file() and not path.is_symlink())
    return hashlib.sha256(listing.encode()).hexdigest()


def _replayed(run: Run, id: str, revision: str, case: Path, want: int | str, reason: str | None, detail: str, *,
              key: str = "", timeout: int | None = None, required: bool = True, env: dict[str, str] | None = None) -> str:
    limit = timeout or REG["budgets"]["replay_timeout_seconds"]
    before = _digest(case)
    got = run.cmd(id.replace("[", "-").replace("]", ""), refuto(
        run, revision, "replay", case, "--jobs", str(REG["budgets"]["jobs"])), run.ws, limit, **(env or {}))
    outcome = decide.replay_outcome(got.exit, said(run), reason, key)
    run.check(id, "certificate-validity", _agrees(outcome, decide.expected(want)),
              f"{detail}: {outcome}", required=required, expected=decide.expected(want),
              observed={"exit": got.exit, "outcome": outcome, "run_digest": before, "reason": reason})
    run.facts.setdefault("replays", {}).setdefault(id.replace(f".{revision}", ""), {})[revision] = {
        "exit": got.exit, "outcome": outcome, "run_digest": before}
    return outcome


def _finding(source: Path, search: str, claim: str) -> tuple[str, str]:
    """The key and recorded assignment of the first certificate of `claim`."""
    table = [line.split("\t") for line in (source / search / "findings.tsv").read_text().splitlines()]
    return next((row[1], row[5]) for row in table if row[0] == claim)


def _forged(how: str, text: str, spec: dict[str, Any], source: Path, recorded: str) -> str:
    if how == "other-object":
        return forge.other_object(text, decide.number_for(recorded, spec["other_number"]))
    if how == "other-claim":
        table = [line.split("\t") for line in (source / spec["search"] / "findings.tsv").read_text().splitlines()]
        donor = next(row[1] for row in table if row[0] != spec["claim"])
        return forge.other_claim(text, (source / spec["search"] / "findings" / f"{donor}.lean").read_text())
    if how == "changed-reference":
        return forge.changed_reference(text, spec["reference"])
    change: Callable[[str], str] = getattr(forge, how.replace("-", "_"))
    return change(text)


def _project(run: Run, name: str, edit: str | None, tag: str) -> Path | None:
    """Our own build of the project a certificate speaks about, with the edit applied by us."""
    recipe = HERE / "fixtures" / ("project-inputs/thirds.toml" if name == "project" else "planted/parity.toml")
    source = HERE / "fixtures" / "project" if name == "project" else B1 / "fixtures" / "parity"
    project = run.ws / "own" / tag
    shutil.copytree(source, project)
    if edit is not None:
        [sed] = [row["sed"] for row in tomllib.loads(recipe.read_text())["mutation"]["edit"] if row["id"] == edit]
        defs = project / ("Thirds" if name == "project" else "Parity") / "Defs.lean"
        old = defs.read_text()
        defs.write_text(subprocess.run(["sed", "--sandbox", sed], input=old, capture_output=True, text=True, check=True).stdout)
        assert defs.read_text() != old
    got = run.cmd(f"own-build-{tag}", run.sandbox(project, "lake", "build"), run.ws)
    return project if got.exit == 0 else None


def _own(run: Run, tag: str, project: Path, text: str, name: str, goal: str) -> Own | str:
    """Compile the certificate to a module, and let other processes judge it. A string says why there is no module."""
    module = project / ".lake" / "build" / "lib" / "lean" / f"{MODULE}.olean"
    module.unlink(missing_ok=True)
    (project / f"{MODULE}.lean").write_text(text)
    got = run.cmd(f"own-compile-{tag}", run.sandbox(project, "lake", "env", "lean", "-o", f"/w/{module.relative_to(project)}",
                                                    f"/w/{MODULE}.lean"), run.ws)
    if not module.is_file():
        return "stopped" if got.timed_out else f"exit {got.exit}"
    got = run.cmd(f"own-kernel-{tag}", run.sandbox(project, "lake", "env", "leanchecker", MODULE), run.ws)
    kernel = True if got.exit == 0 else False if got.exit == 1 and "declaration type mismatch" in said(run) else None
    (project / "Goal.lean").write_text(f"import {MODULE}\n\ntheorem Rlt.goal : {goal} := @{name}\n\n#print axioms {name}\n")
    got = run.cmd(f"own-goal-{tag}", run.sandbox(project, "lake", "env", "lean", "/w/Goal.lean"), run.ws)
    output = said(run)
    proves = True if got.exit == 0 else False if got.exit == 1 and "is expected to have type" in output else None
    lines = [line for line in output.splitlines() if line.startswith(f"'{name}' ")]
    return Own(kernel, proves, b1._standard(lines[0]) if len(lines) == 1 else None)


def forgeries(run: Run) -> None:
    """H3: each registered change to a certificate, first by our own check, then by both revisions."""
    table: dict[str, Any] = {}
    for context, spec in REG["contexts"].items():
        source = saved(run, spec["run"])
        key, recorded = _finding(source, spec["search"], spec["claim"])
        place = Path(spec["search"]) / "findings" / f"{key}.lean"
        text = (source / place).read_text()
        name = forge.cut(text).name
        project = _project(run, spec["run"], spec["edit"], context)
        if project is None:
            run.check(f"own.{context}.build", "execution", "INCONCLUSIVE", "our own build of the project failed")
            continue
        own = _own(run, context, project, text, name, spec["goal"])
        run.check(f"own.{context}.untouched", "kernel-acceptance", own == Own(True, True, True),
                  "kernel, hand-written goal and axioms, each in its own process", expected=asdict(Own(True, True, True)),
                  observed=own if isinstance(own, str) else asdict(own))
        table[context] = {"certificate": key, "untouched": own if isinstance(own, str) else asdict(own), "forgeries": {}}
        for how in spec["forgeries"]:
            case = REG["forgeries"][how]
            changed = _forged(how, text, spec, source, recorded)
            assert changed != text
            own = _own(run, f"{context}-{how}", project, changed, name, spec["goal"])
            want = "exit 0" if case["own"] is None else Own(**case["own"])
            run.check(f"own.{context}.{how}", "goal-correspondence", own == want,
                      f"{case['what']}: " + ("it leaves no module at all" if case["own"] is None else "the registered pattern"),
                      expected=case["own"], observed=own if isinstance(own, str) else asdict(own))
            row: dict[str, Any] = {"own": None if isinstance(own, str) else asdict(own), "mechanism": case["mechanism"]}
            for revision in REVISIONS:
                copied = _copy(run, spec["run"], f"{context}-{how}-{revision}")
                (copied / place).write_text(changed)
                want_exit = case["affected"] if revision == "affected" else 1
                row[revision] = _replayed(run, f"forgery.{context}.{how}.{revision}", revision, copied, want_exit,
                                          case["reason"], case["what"], key=key)
            table[context]["forgeries"][how] = row
    run.facts["forgeries"] = table


def _pair(run: Run, id: str, name: str, spec: dict[str, Any], change: Callable[[Path], None], *,
          key: str = "") -> None:
    for revision in REVISIONS:
        case = _copy(run, name, f"{id.rpartition('.')[2]}-{revision}")
        change(case)
        amended = f"{id}.{revision}" == AMENDED["case"]
        reason = AMENDED["observed_reason"] if amended else spec.get("reason")
        outcome = _replayed(run, f"{id}.{revision}", revision, case, spec[revision], reason, spec["what"], key=key,
                            required=not amended)
        if amended:
            run.check("findings.F-015", "finding", outcome == "REJECTED" or _agrees(outcome, "REJECTED"),
                      "as amended: replay of a project separation still loads the compiled modules saved in the run",
                      expected=AMENDED["observed_reason"], observed=outcome)


def records(run: Run) -> None:
    """Changed records, and H4: changed or damaged build output saved in a run."""
    spec = REG["contexts"]["planted-definitions"]
    key, _ = _finding(saved(run, spec["run"]), spec["search"], spec["claim"])
    edits = Path("definitions/parity/edits")

    def relabel(case: Path) -> None:
        path = case / spec["search"] / "findings.tsv"
        rows = [line.split("\t") for line in path.read_text().splitlines()]
        for row in rows:
            if row[1] == key:
                row[5] = f'[["n", "{decide.number_for(row[5], spec["other_number"])}:ℕ"]]'
        path.write_text("".join("\t".join(row) + "\n" for row in rows))

    _pair(run, "ledger.recorded-object", spec["run"], REG["ledger"]["recorded-object"], relabel, key=key)
    _pair(run, "ledger.certificate-missing", spec["run"], REG["ledger"]["certificate-missing"],
          lambda case: (case / spec["search"] / "findings" / f"{key}.lean").unlink())

    def forged_detection(case: Path) -> None:
        good, other = case / edits / "accepts-odd", case / edits / "faithful"
        for part in ("overlay", "fuzz"):
            shutil.rmtree(other / part)
            shutil.copytree(good / part, other / part)
        path = case / "definitions/parity/planted.tsv"
        rows = {line.split("\t")[0]: line.split("\t") for line in path.read_text().splitlines()}
        rows["faithful"][3:7] = rows["accepts-odd"][3:7]
        path.write_text("".join("\t".join(row) + "\n" for row in rows.values()))
        record = json.loads((case / "planted.json").read_text())
        record["definition_witnesses"]["faithful"] = record["definition_witnesses"]["accepts-odd"]
        (case / "planted.json").write_text(json.dumps(record))

    def recipe(case: Path) -> None:
        path = case / "recipe" / "parity.toml"
        assert "n % 2 < 2" in path.read_text()
        path.write_text(path.read_text().replace("n % 2 < 2", "n % 2 < 3"))

    def damage(edit: str) -> Callable[[Path], None]:
        def change(case: Path) -> None:
            modules = list((case / edit).rglob("*.olean"))
            assert modules
            for path in modules:
                path.write_bytes(b"not a compiled module")
        return change

    changes: dict[str, Callable[[Path], None]] = {
        "forged-detection": forged_detection, "changed-recipe": recipe,
        "damaged-definitions": damage("definitions/parity/edits/accepts-odd"),
        "damaged-planted-separation": damage("statement/separate/parity/edits/accepts-odd"),
        "damaged-project-separation": damage("subjects/0001/statement/separate/1-thirds/edits/small-rejects-1")}
    for how, case in REG["overlays"].items():
        _pair(run, f"overlay.{how}", case["run"], case, changes[how])
    project = _project(run, "planted-definitions", "faithful", "faithful")
    if project is None:
        run.check("own.forged-detection", "execution", "INCONCLUSIVE", "our own build of the faithful edit failed")
        return
    text = (saved(run, spec["run"]) / spec["search"] / "findings" / f"{key}.lean").read_text()
    module = project / ".lake" / "build" / "lib" / "lean" / f"{MODULE}.olean"
    own = _own(run, "faithful", project, text, forge.cut(text).name, spec["goal"])
    run.check("own.forged-detection", "kernel-acceptance", own == "exit 1" and not module.exists() and
              "refuto: not refuted" in said(run), "the certificate of accepts-odd does not compile at the faithful edit, "
              "so the forged detection is false", observed=own if isinstance(own, str) else asdict(own))


def infrastructure(run: Run) -> None:
    """A replay that could not run is never a rejection. Each uses a certificate that would be rejected."""
    spec = REG["contexts"]["planted-definitions"]
    key, _ = _finding(saved(run, spec["run"]), spec["search"], spec["claim"])
    reason = REG["forgeries"]["weakened"]["reason"]
    cases: list[tuple[str, dict[str, str], int | None]] = [("no-sandbox", {"REFUTO_STAGE0_RUNTIME": "rlt-unavailable"}, None),
                                                          ("stopped", {}, 2)]
    for how, extra, timeout in cases:
        case = _copy(run, spec["run"], how)
        path = case / spec["search"] / "findings" / f"{key}.lean"
        path.write_text(forge.weakened(path.read_text()))
        wanted = REG["infrastructure"][how]
        _replayed(run, f"infrastructure.{how}.corrected", "corrected", case, wanted["outcome"], reason, wanted["what"],
                  key=key, timeout=timeout, env=extra)


def state(run: Run) -> None:
    """F-014: whether a failed replay spoils the next one, after the original certificate is back."""
    spec, seen = REG["state"], {}
    for kind, context in (("planted", "planted-definitions"), ("project", "project-definitions")):
        where = REG["contexts"][context]
        key, _ = _finding(saved(run, where["run"]), where["search"], where["claim"])
        for revision in REVISIONS:
            case = _copy(run, where["run"], f"state-{revision}")
            path = case / where["search"] / "findings" / f"{key}.lean"
            good = path.read_text()
            path.write_text(forge.unfinished(good))
            first = run.cmd(f"state-{kind}-{revision}-spoiled", refuto(run, revision, "replay", case, "--jobs", "2"), run.ws, 1200)
            path.write_text(good)
            again = run.cmd(f"state-{kind}-{revision}-restored", refuto(run, revision, "replay", case, "--jobs", "2"), run.ws, 1200)
            seen[f"{kind}.{revision}"] = [first.exit, again.exit]
            run.check(f"findings.F-014.{kind}.{revision}", "finding", first.exit == 1 and again.exit == spec[kind][revision],
                      f"{spec['what']}: exit {again.exit}", required=False, expected=spec[kind][revision], observed=[first.exit, again.exit])
    run.facts["state"] = seen


def regression(run: Run) -> None:
    """H5 and H6: the sealed 001B1 stages, unmodified, with the corrected revision in the place of PR #4 and PR #5."""
    spec, pin = REG["regression"], REG["refuto"]["revisions"]["corrected"]
    b1.REG["refuto"] = copy.deepcopy(b1.REG["refuto"])
    for name in spec["names"]:
        b1.REG["refuto"]["revisions"][name] = {**pin, "role": spec["names"][name]}
    ws, evidence = run.ws / "b1", run.evidence / "001b1-regression"
    evidence.mkdir()
    (ws / "tmp").mkdir()
    sub = Run(ws, evidence)
    SUB.append(sub)
    for stage in spec["stages"]:
        print(f"\n-- 001B1 stage: {stage} (pr4 = corrected revision, pr5 = its second checkout)", flush=True)
        try:
            b1.STAGES[stage](sub)
        except (AssertionError, KeyError, ValueError, OSError, subprocess.SubprocessError) as error:
            sub.check(f"{stage}.completed", "execution", "INCONCLUSIVE", f"the stage stopped: {type(error).__name__}: {error}")
    history = {c["id"]: c["status"] for c in json.loads((B1 / "evidence" / "results.json").read_text())["checks"]}
    now = {check.id: str(check.status) for check in sub.checks}
    rows = decide.differences(history, now, spec["changed_expectations"], spec["may_differ"])
    print("\n-- comparison with the sealed 001B1 outcomes", flush=True)
    unexpected = [asdict(row) for row in rows if row.allowed is None]
    compared = sum(1 for id in history if id.startswith(decide.KEPT) or not id.startswith(decide.SKIPPED))
    run.facts["regression"] = {"compared": compared, "differences": [asdict(row) for row in rows], "facts": sub.facts}
    run.check("regression.outcomes", "execution", compared > 0 and not unexpected,
              f"{compared} outcomes of 001B1 are the same, apart from the registered differences", expected=[], observed=unexpected)
    missed = [f"{check.id}: {check.status}" for check in sub.checks if check.required and check.status != "PASS"]
    run.check("regression.required", "execution", bool(sub.checks) and not missed, "every required 001B1 check passes",
              observed=missed or sum(check.required for check in sub.checks))
    changed = [row for row in rows if row.id == "findings.F-009"]
    run.check("findings.F-009", "finding", len(changed) == 1 and changed[0].allowed is not None,
              "the registered change: the 001B1 defect check now fails, because replay rejects the weakened certificate",
              expected=spec["changed_expectations"]["findings.F-009"]["now"], observed=now.get("findings.F-009"))
    for finding, id in spec["outstanding"].items():
        run.check(f"findings.{finding}", "finding", now.get(id) == "PASS", "outstanding: the 001B1 observation is unchanged",
                  required=False, observed=now.get(id))


def untouched(run: Run) -> None:
    for name in REVISIONS:
        root = checkout(run, name)
        changed = git(root, "status", "--porcelain")[1].decode().splitlines()
        tree = git(root, "rev-parse", "HEAD^{tree}")[1].decode().strip()
        run.check(f"identity.untouched-{name}", "identity", not changed and tree == REG["refuto"]["revisions"][name]["tree"],
                  "the checkout is unmodified after every stage", observed=changed)


def hypotheses(run: Run) -> dict[str, str]:
    """One verdict per registered hypothesis: the worst status among its checks. Exit 0 says less than these do."""
    parts = {"H1": ("reproducer.",), "H2": ("runs.",), "H3": ("forgery.", "ledger."), "H4": ("overlay.", "own.forged-detection"),
             "H5": ("regression.", "findings.F-009"), "H6": ("findings.F-008", "findings.F-010")}
    order = ("FAIL", "INCONCLUSIVE", "TIMEOUT", "UNSUPPORTED", "PASS")
    seen = {name: {str(c.status) for c in run.checks if c.id.startswith(prefixes)} for name, prefixes in parts.items()}
    return {name: next((status for status in order if status in found), "INCONCLUSIVE") for name, found in seen.items()}


SUB: list[Run] = []
STAGES: dict[str, Callable[[Run], None]] = {
    "host": b1.host, "harness": harness, "identity": identity, "reproducer": reproducer, "runs": runs, "forgeries": forgeries,
    "records": records, "infrastructure": infrastructure, "state": state, "regression": regression, "untouched": untouched}


def seal(run: Run, stages: Sequence[str], started: float, free: int) -> int:
    required = [check for check in run.checks if check.required]
    status = 1 if any(c.status == "FAIL" for c in required) else 3 if any(c.status != "PASS" for c in required) else 0
    everything = [run, *SUB]
    commands = [command for one in everything for command in one.commands]
    least = min(one.least_free for one in everything)
    size = {(info.st_dev, info.st_ino): info.st_blocks * 512 for path in run.ws.rglob("*") if (info := path.lstat())}
    results = {
        "schema": "rlt-refuto-001b2/results/1", "milestone": REG["milestone"],
        "candidate_commit": git(REPO, "rev-parse", "HEAD")[1].decode().strip(),
        "candidate_modified": git(REPO, "status", "--porcelain", "--", str(HERE))[1].decode().splitlines(),
        "registration_sha256": sha256(HERE / "registration.json"),
        "harness_sha256": {path.name: sha256(path) for path in sorted(HARNESS.iterdir()) if path.is_file()},
        "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)), "seconds": round(time.time() - started),
        "stages": list(stages), "exit": status, "hypotheses": hypotheses(run),
        "amendment_sha256": sha256(HERE / "amendment-001.json"),
        "counts": {"required": dict(Counter(c.status for c in required)),
                   "not_required": dict(Counter(c.status for c in run.checks if not c.required)),
                   "regression_required": dict(Counter(c.status for one in SUB for c in one.checks if c.required)),
                   "regression_not_required": dict(Counter(c.status for one in SUB for c in one.checks if not c.required))},
        "resources": {"disk_free_before_mb": free, "disk_peak_mb": max(0, free - (least >> 20)),
                      "workspace_mb": sum(size.values()) >> 20, "peak_memory_mb": max((c.peak_rss_mb for c in commands), default=0),
                      "memory_method": "proportional set size of a command's process tree, sampled every 0.5 s; a lower bound",
                      "unreadable_processes": len(b1.run_unread)},
        "facts": run.facts, "checks": [asdict(c) for c in run.checks],
        "regression_checks": [asdict(c) for one in SUB for c in one.checks], "commands": [asdict(c) for c in commands]}
    (run.evidence / "results.json").write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n")
    comparison = {"schema": "rlt-refuto-001b2/comparison/1", "revisions": REG["refuto"]["revisions"],
                  **{part: run.facts.get(part) for part in ("reproducer", "replays", "forgeries", "state")},
                  "regression": {k: v for k, v in run.facts.get("regression", {}).items() if k != "facts"}}
    (run.evidence / "comparison.json").write_text(json.dumps(comparison, indent=1, ensure_ascii=False) + "\n")
    lines = [f"{sha256(path)}  {path.relative_to(run.evidence).as_posix()}" for path in sorted(run.evidence.rglob("*"))
             if path.is_file() and path.name != "RUN-MANIFEST.sha256"]
    (run.evidence / "RUN-MANIFEST.sha256").write_text("\n".join(lines) + "\n")
    print(f"\nrequired {results['counts']['required']}  other {results['counts']['not_required']}")
    print(f"001B1 regression: required {results['counts']['regression_required']}  other {results['counts']['regression_not_required']}")
    print(f"hypotheses: {' '.join(f'{name}={verdict}' for name, verdict in results['hypotheses'].items())}")
    for check in run.checks:
        if check.status != "PASS":
            print(f"  [{check.status}] {check.id}{'' if check.required else ' (not required)'}")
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
        except b1.CannotStart as error:
            print(f"[CANNOT START] {error}", file=sys.stderr)
            return 2
        except (AssertionError, KeyError, ValueError, OSError, StopIteration, subprocess.SubprocessError) as error:
            run.check(f"{stage}.completed", "execution", "INCONCLUSIVE", f"the stage stopped: {type(error).__name__}: {error}")
    return seal(run, options.stages, started, free)


if __name__ == "__main__":
    sys.exit(main())
