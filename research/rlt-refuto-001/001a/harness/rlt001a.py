#!/usr/bin/env python3
"""RLT-REFUTO-001A baseline reproduction and acceptance harness.

Standard library only (Python 3.14), so that it shares no dependency with the software it checks. It clones the
registered commits into a fresh workspace, runs every check there, and writes `results.json`, one directory per
command, and an evidence manifest. It never changes the registered repositories.

Exit status: 0 every required check is PASS; 1 a required check is FAIL; 3 no FAIL, but a required check is
UNSUPPORTED, TIMEOUT or INCONCLUSIVE; 2 the harness could not run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shlex
import shutil
import signal
import subprocess
import sys
import tarfile
import threading
import time
import tomllib
import urllib.request
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal
from xml.etree import ElementTree

type Status = Literal["PASS", "FAIL", "UNSUPPORTED", "TIMEOUT", "INCONCLUSIVE"]
type Dimension = Literal["identity", "artifact-integrity", "provenance", "isolation", "execution", "certificate-validity",
                         "kernel-acceptance", "goal-correspondence", "coverage", "finding"]

HERE: Path = Path(__file__).resolve().parent.parent
REG: dict[str, Any] = json.loads((HERE / "registration.json").read_text())
STAGES: tuple[str, ...] = ("host", "identity", "refuto", "example", "certificates", "sealed", "corrigenda", "errata",
                           "findings", "calibration", "calibration-audit")
DEFAULT_STAGES: tuple[str, ...] = STAGES[:-2]
STANDARD_AXIOMS: frozenset[str] = frozenset({"propext", "Classical.choice", "Quot.sound"})
PASSED_ENV: tuple[str, ...] = ("HOME", "PATH", "LANG", "HTTPS_PROXY", "https_proxy", "NO_PROXY", "no_proxy", "SSL_CERT_FILE",
                               "SSL_CERT_DIR", "GIT_SSL_CAINFO", "CURL_CA_BUNDLE", "UV_CACHE_DIR", "UV_PYTHON_INSTALL_DIR")
MARK: str = "refuto.kernel\t"


@dataclass
class Command:
    name: str
    argv: list[str]
    cwd: str
    exit: int | None
    timed_out: bool
    seconds: float
    peak_rss_mb: int  # largest sampled sum of resident memory over the command's process tree; shared pages count twice
    stdout_sha256: str
    stderr_sha256: str


@dataclass
class Check:
    id: str
    dimension: Dimension
    status: Status
    required: bool
    detail: str
    expected: Any = None
    observed: Any = None


def sha256(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def _tree_rss_kb(root: int) -> int:
    parent: dict[int, int] = {}
    rss: dict[int, int] = {}
    page = os.sysconf("SC_PAGE_SIZE") // 1024
    for entry in Path("/proc").iterdir():
        if not entry.name.isdecimal():
            continue
        try:
            rest = (entry / "stat").read_text().rpartition(")")[2].split()
        except (OSError, UnicodeDecodeError):
            continue
        parent[int(entry.name)], rss[int(entry.name)] = int(rest[1]), int(rest[21]) * page
    total = 0
    for pid, used in rss.items():
        up = pid
        while up not in (root, 0, 1) and up in parent:
            up = parent[up]
        total += used if up == root else 0
    return total


@dataclass
class Run:
    ws: Path
    evidence: Path
    commands: list[Command] = field(default_factory=list)
    checks: list[Check] = field(default_factory=list)
    facts: dict[str, Any] = field(default_factory=dict)
    least_free: int = 1 << 62  # the smallest sampled free space, in bytes

    @property
    def refuto(self) -> Path:
        return self.ws / "baseline" / "refuto"

    @property
    def elan(self) -> Path:
        return Path(os.environ.get("ELAN_HOME", str(Path.home() / ".elan"))).resolve()

    @property
    def toolchain(self) -> Path:
        name: str = REG["lean"]["toolchain"]
        return self.elan / "toolchains" / name.replace("/", "--").replace(":", "---")

    def env(self, **extra: str) -> dict[str, str]:
        kept = {name: os.environ[name] for name in PASSED_ENV if name in os.environ}
        return {**kept, "ELAN_HOME": str(self.elan), "REFUTO_STAGE0_RUNTIME": "bwrap",
                "REFUTO_STAGE0_WORK": str(self.ws / "stage0"), "TMPDIR": str(self.ws / "tmp"),
                "MATHLIB_CACHE_DIR": str(self.ws / "mathlib-cache"), "NO_COLOR": "1", "_TYPER_FORCE_DISABLE_TERMINAL": "1",
                "UV_SYSTEM_CERTS": "1", "PYTHONDONTWRITEBYTECODE": "1", **extra}

    def cmd(self, name: str, argv: Sequence[str | Path], cwd: Path, timeout: int = 600, **extra: str) -> Command:
        """Run one command; keep its argv, output, exit status, wall time and sampled memory."""
        words = [str(word) for word in argv]
        where = self.evidence / "commands" / f"{len(self.commands) + 1:03d}-{name}"
        where.mkdir(parents=True)
        peak, done = 0, threading.Event()
        started = time.monotonic()
        with (where / "stdout.txt").open("wb") as out, (where / "stderr.txt").open("wb") as err:
            process = subprocess.Popen(words, cwd=cwd, env=self.env(**extra), stdout=out, stderr=err,
                                       stdin=subprocess.DEVNULL, start_new_session=True)

            def sample() -> None:
                nonlocal peak
                while not done.wait(0.5):
                    peak = max(peak, _tree_rss_kb(process.pid))
                    self.least_free = min(self.least_free, shutil.disk_usage(self.ws).free)

            watcher = threading.Thread(target=sample, daemon=True)
            watcher.start()
            late = False
            try:
                process.wait(timeout)
            except subprocess.TimeoutExpired:
                late = True
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
            done.set()
            watcher.join()
        got = Command(name, words, str(cwd), None if late else process.returncode, late,
                      round(time.monotonic() - started, 2), peak // 1024, sha256(where / "stdout.txt"),
                      sha256(where / "stderr.txt"))
        (where / "command.json").write_text(json.dumps(
            {**asdict(got), "shell": shlex.join(words), "timeout": timeout, "extra_env": extra}, indent=1) + "\n")
        self.commands.append(got)
        print(f"  $ {name}: exit {got.exit}{' TIMEOUT' if late else ''} {got.seconds}s {got.peak_rss_mb}MB", flush=True)
        return got

    def out(self, index: int = -1, stream: str = "stdout") -> str:
        number = len(self.commands) + index + 1 if index < 0 else index
        [where] = (self.evidence / "commands").glob(f"{number:03d}-*")
        return (where / f"{stream}.txt").read_text(errors="replace")

    def check(self, id: str, dimension: Dimension, ok: bool | Status, detail: str, *, required: bool = True,
              expected: Any = None, observed: Any = None) -> bool:
        status: Status = ok if isinstance(ok, str) else ("PASS" if ok else "FAIL")
        self.checks.append(Check(id, dimension, status, required, detail, expected, observed))
        print(f"[{status}] {id}: {detail}", flush=True)
        return status == "PASS"

    def exits(self, id: str, dimension: Dimension, got: Command, want: int, detail: str, *, required: bool = True) -> bool:
        ok: bool | Status = "TIMEOUT" if got.timed_out else got.exit == want
        return self.check(id, dimension, ok, detail, required=required, expected=f"exit {want}", observed=f"exit {got.exit}")

    def uv(self, project: Path, *words: str | Path) -> list[str | Path]:
        return ["uv", "run", "--locked", "--project", project, *words]

    def sandbox(self, project: Path, *words: str | Path, packages: Path | None = None) -> list[str | Path]:
        """bwrap: no network, no home directory, only `project` writable (and its Lake packages, if shared)."""
        shared: list[str | Path] = ["--bind", packages, "/w/.lake/packages"] if packages is not None else []
        return ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv", "--ro-bind", "/usr", "/usr",
                "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
                "--ro-bind", "/etc/ld.so.cache", "/etc/ld.so.cache", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
                "--ro-bind", self.toolchain, "/toolchain", "--bind", project, "/w", *shared, "--setenv", "HOME", "/tmp",
                "--setenv", "PATH", "/toolchain/bin:/usr/bin:/bin", "--setenv", "LANG", "C.UTF-8", "--chdir", "/w", *words]


def git(repo: Path, *words: str) -> tuple[int, bytes]:
    got = subprocess.run(["git", "-C", str(repo), *words], capture_output=True, check=False)
    return got.returncode, got.stdout


def fetch(url: str, digest: str, dest: Path) -> bool:
    """Download `url` to `dest`; keep it only if its SHA-256 is `digest`."""
    if not dest.is_file():
        part = dest.with_name(f"{dest.name}.part")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=300) as reply, part.open("wb") as out:
            shutil.copyfileobj(reply, out)
        part.replace(dest)
    if sha256(dest) == digest:
        return True
    dest.unlink()
    return False


# ---------------------------------------------------------------- stages


def host(run: Run) -> None:
    memory = {line.split(":")[0]: int(line.split()[1]) // 1024 for line in Path("/proc/meminfo").read_text().splitlines()
              if line.startswith(("MemTotal", "SwapTotal"))}
    release = dict(line.split("=", 1) for line in Path("/etc/os-release").read_text().splitlines() if "=" in line)
    run.facts["host"] = {"os": release.get("PRETTY_NAME", "?").strip('"'), "kernel": platform.release(),
                         "machine": platform.machine(), "cpus": os.cpu_count(), "memory_mb": memory, "uid": os.getuid(),
                         "python": platform.python_version()}
    versions: dict[str, str] = {}
    for tool in ("git", "uv", "bwrap", "elan"):
        found = shutil.which(tool)
        versions[tool] = (subprocess.run([tool, "--version"], capture_output=True, text=True).stdout.strip()
                          if found else "MISSING")
    run.facts["tools"] = versions
    needed = {tool: text for tool, text in versions.items() if tool != "elan"}
    if not run.check("host.tools", "execution", "MISSING" not in needed.values(), "git, uv and bubblewrap are installed",
                     observed=versions):
        raise SystemExit(2)
    if not run.toolchain.is_dir():
        archive = run.ws / "downloads" / "lean.tar.zst"
        if not run.check("host.toolchain-archive", "artifact-integrity",
                         fetch(REG["lean"]["archive"], REG["lean"]["archive_sha256"], archive),
                         "the official Lean archive matches the registered digest"):
            raise SystemExit(2)
        staging = run.toolchain.with_name(f"{run.toolchain.name}.rlt-staging")
        staging.mkdir(parents=True)
        with tarfile.open(archive, "r:zst") as tar:
            tar.extractall(staging, filter="tar")
        next(staging.iterdir()).replace(run.toolchain)
        staging.rmdir()
        archive.unlink()
    probe = run.ws / "probe"
    probe.mkdir()
    script = ("readlink /proc/self/ns/user /proc/self/ns/net /proc/self/ns/pid; tail -n +3 /proc/net/dev; "
              "if (exec 3<>/dev/tcp/1.1.1.1/443) 2>/dev/null; then echo REACHED; else echo no-network; fi; "
              "if [ -e /home ] || [ -e /root ]; then echo HOME-VISIBLE; else echo no-home; fi; lean --version")
    got = run.cmd("sandbox-probe", run.sandbox(probe, "bash", "-c", script), run.ws, 60)
    seen = run.out()
    outside = [os.readlink(f"/proc/self/ns/{name}") for name in ("user", "net", "pid")]
    interfaces = [line.split(":")[0].strip() for line in seen.splitlines() if ":" in line and line.lstrip().startswith(("lo", "e", "w"))]
    isolated = (got.exit == 0 and "no-network" in seen and "no-home" in seen and not set(outside) & set(seen.splitlines())
                and "REACHED" not in seen)
    if not run.check("host.sandbox", "isolation", isolated,
                     "bubblewrap gives fresh user, network and PID namespaces, no network and no home directory",
                     observed={"outside": outside, "inside": seen.splitlines()[:3], "interfaces": interfaces}):
        raise SystemExit(2)
    run.check("host.lean", "identity", f"commit {REG['lean']['commit']}" in seen, "Lean reports the registered release commit",
              expected=REG["lean"]["commit"], observed=seen.splitlines()[-1])
    run.facts["lean_binaries"] = {name: sha256(run.toolchain / name) for name in ("bin/lean", "bin/lake", "bin/leanchecker")}


def identity(run: Run) -> None:
    for name, repo in REG["repositories"].items():
        path = run.ws / "baseline" / name
        got = run.cmd(f"clone-{name}", ["git", "clone", "--quiet", repo["fork"], path], run.ws, 600)
        if got.exit != 0:
            run.check(f"identity.{name}.clone", "identity", "INCONCLUSIVE", "the fork could not be cloned")
            raise SystemExit(2)
        tree = git(path, "rev-parse", f"{repo['commit']}^{{tree}}")[1].decode().strip()
        run.check(f"identity.{name}.tree", "identity", tree == repo["tree"], "the registered commit has the registered tree",
                  expected=repo["tree"], observed=tree)
        main = git(path, "rev-parse", "origin/main")[1].decode().strip()
        run.check(f"identity.{name}.main", "identity", main == repo["commit"], "the fork's main is still the registered commit",
                  expected=repo["commit"], observed=main)
        run.check(f"identity.{name}.fsck", "artifact-integrity", git(path, "fsck", "--full")[0] == 0,
                  "git fsck finds no damaged object")
        changed = git(path, "diff", "--name-status", repo["commit"], f"origin/{REG['branch']}")[1].decode().splitlines()
        outside = [row for row in changed if not (row.startswith("A\t") and
                                                  row[2:].startswith(tuple(REG["allowed_branch_paths"])))]
        run.check(f"identity.{name}.branch", "identity", not outside,
                  f"the research branch only adds files under {' and '.join(REG['allowed_branch_paths'])}", observed=outside)
        remote = subprocess.run(["git", "ls-remote", repo["upstream"], "refs/heads/main"], capture_output=True, text=True,
                                env=run.env()).stdout.split()
        run.check(f"identity.{name}.upstream", "identity", "PASS" if remote[:1] == [repo["commit"]] else "INCONCLUSIVE",
                  "upstream main equals the registered commit (upstream may move on after registration)", required=False,
                  expected=repo["commit"], observed=remote[:1])
        run.cmd(f"checkout-{name}", ["git", "-C", path, "checkout", "--quiet", "--detach", repo["commit"]], run.ws)


def _pytest_counts(xml: Path) -> dict[str, int]:
    suite = ElementTree.parse(xml).getroot().find("testsuite")
    assert suite is not None
    n = {key: int(suite.get(key, "0")) for key in ("tests", "failures", "errors", "skipped")}
    return {**n, "passed": n["tests"] - n["failures"] - n["errors"] - n["skipped"]}


def refuto(run: Run) -> None:
    root = run.refuto
    run.exits("refuto.sync", "execution", run.cmd("uv-sync", ["uv", "sync", "--locked"], root, 900), 0, "locked install")
    run.exits("refuto.ruff", "execution", run.cmd("ruff", ["uv", "run", "--locked", "ruff", "check", "src", "tests"], root), 0, "ruff")
    run.exits("refuto.mypy", "execution", run.cmd("mypy", ["uv", "run", "--locked", "mypy"], root), 0, "mypy")
    run.exits("refuto.build", "execution", run.cmd("uv-build", ["uv", "build"], root), 0, "sdist and wheel build")
    xml = run.evidence / "junit"
    xml.mkdir()
    pytest = ["uv", "run", "--locked", "python", "-m", "pytest", "-q", "-rs", "-p", "no:cacheprovider"]
    got = run.cmd("pytest-default", [*pytest, f"--junitxml={xml / 'default.xml'}", "tests"], root, 1800, REFUTO_TEST_DIST="dist")
    if run.exits("refuto.pytest", "execution", got, 0, "the default test suite (Lean tests skip themselves)"):
        run.facts["pytest_default"] = _pytest_counts(xml / "default.xml")
    lean = {"REFUTO_TEST_DIST": "dist", "REFUTO_FUZZ_LEAN": "1"}
    got = run.cmd("pytest-ci-lean", [
        *pytest, f"--junitxml={xml / 'ci-lean.xml'}",
        "tests/install/test_wheel.py::test_the_installed_wheel_audits_and_replays_a_git_project[explicit]",
        "tests/install/test_wheel.py::test_the_installed_wheel_tests_the_minimal_fixture[recipe]"], root, 1800, **lean)
    counts = _pytest_counts(xml / "ci-lean.xml") if not got.timed_out else {}
    run.check("refuto.ci-lean", "execution", "TIMEOUT" if got.timed_out else got.exit == 0 and counts["passed"] == 2,
              "both installed-wheel Lean tests of the upstream CI contract ran and passed", expected={"passed": 2},
              observed=counts)
    got = run.cmd("pytest-kernel-lean", [*pytest, "-m", "lean", f"--junitxml={xml / 'kernel-lean.xml'}", "tests/kernel"],
                  root, 1800, **lean)
    if run.exits("refuto.kernel-lean", "execution", got, 0, "the Lean-marked tests of the checker (tests/kernel)"):
        run.facts["pytest_kernel_lean"] = _pytest_counts(xml / "kernel-lean.xml")


def _normal(summary: dict[str, Any]) -> list[dict[str, Any]]:
    """The rows of a `refuto result --json` without run-specific paths; a certificate keeps its content key."""
    rows: list[dict[str, Any]] = []
    for row in summary["rows"]:
        key = Path(row["certificate"]) if row["certificate"] else None
        kept = {k: row[k] for k in ("target", "step", "direction", "state", "kind", "subject", "verdict", "form", "bearing",
                                    "blocking", "axioms", "reason", "edit")}
        rows.append({**kept, "certificate": None if key is None else key.name if key.name != "Batch.lean"
                     else f"{key.parent.name}/{key.name}"})
    return sorted(rows, key=lambda row: json.dumps(row, sort_keys=True))


def _replay_counts(text: str) -> dict[str, int]:
    """`Claimed proofs: 12 expected, 12 checked, 0 failed, 0 unsupported.`"""
    for line in text.splitlines():
        head, _, tail = line.partition("Claimed proofs: ")
        if not head and tail:
            return {part.split()[1]: int(part.split()[0]) for part in tail.rstrip(".").split(", ")}
    return {}


def example(run: Run) -> None:
    spec, cli = REG["example"], run.uv(run.refuto, "refuto")
    base = run.ws / "example"
    base.mkdir()
    fixture = base / "fixture"
    run.exits("example.copy", "execution", run.cmd("example", [*cli, "example", fixture], base), 0, "refuto example")
    run.exits("example.toolchain", "execution", run.cmd("check-toolchain", [*cli, "check-toolchain", "minimal"], fixture), 0,
              "refuto check-toolchain")
    run.exits("example.build", "kernel-acceptance",
              run.cmd("lake-build", run.sandbox(fixture / "minimal", "lake", "build"), fixture), 0,
              "the example builds offline in the sandbox")
    ask = ["test", "minimal", "--reference", "references.json", "--edits", "edits/minimal.toml"]
    run.exits("example.dry-run", "execution", run.cmd("dry-run", [*cli, *ask, "--dry-run", "--json"], fixture), 0, "dry run")
    got = run.cmd("test", [*cli, *ask, "--run-dir", base / "run", "--jobs", str(spec["jobs"]), "-t",
                           f"{spec['seconds_per_search']}s"], fixture, 1800)
    run.exits("example.test", "execution", got, spec["expected_test_exit"],
              "refuto test exits 1, the documented verdict for a blocking finding (not a tool failure)")
    got = run.cmd("result", [*cli, "result", base / "run", "--json"], fixture)
    summary = json.loads(run.out())
    run.check("example.result", "execution", got.exit == summary["exit_code"] == 1 and not summary["build_changed"],
              "refuto result agrees with the test verdict", expected=1, observed=[got.exit, summary["exit_code"]])
    rows = _normal(summary)
    (run.evidence / "example-summary.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n")
    has = {(row["subject"], row["verdict"], row["edit"], row["blocking"]) for row in rows}
    want = {("Reference/three_not_even", "refuted", None, True), ("Reference/main_contract", "proved", None, False),
            ("Reference/main_contract", "separation", "admissible-reject-1", True), ("Reference/main_weak", "proved", None, False),
            ("Minimal.bounded", "vacuous", None, True)}
    run.check("example.findings", "certificate-validity", want <= has,
              "3 is accepted as even; main_contract has both a proof and a separation; bounded is vacuous",
              expected=sorted(map(str, want)), observed=sorted(map(str, want - has)) or "all present")
    run.check("example.separation-scope", "coverage", ("Reference/main_weak", "separation") not in {row[:2] for row in has},
              "main_weak, which restates the theorem, has no separation")
    blocking = sum(row["blocking"] for row in rows)
    run.check("example.blocking", "coverage", blocking == spec["expected_blocking"], "blocking findings",
              expected=spec["expected_blocking"], observed=blocking)
    extra = sorted({axiom for row in rows for axiom in row["axioms"] or []} - STANDARD_AXIOMS - {"none"})
    run.check("example.axioms", "certificate-validity", not extra, "certificates use only the three standard axioms", observed=extra)
    [gamma] = (base / "run").glob("subjects/*/statement/separate/*/edits/admissible-reject-1/gamma.json")
    run.facts["example_model_check"] = json.loads(gamma.read_text())
    got = run.cmd("replay", [*cli, "replay", base / "run"], fixture, 1800)
    counts = _replay_counts(run.out(stream="stderr") + "\n" + run.out())
    run.check("example.replay", "certificate-validity", got.exit == 0 and counts == spec["expected_replay"],
              "same-workspace replay checks every claimed proof; unsupported is counted apart from checked",
              expected=spec["expected_replay"], observed=counts)
    run.exits("example.export", "execution",
              run.cmd("export", [*cli, "replay", base / "run", "--export", base / "export"], fixture), 0, "replay export")
    _fresh_replay(run, base / "export", "example.fresh-replay",
                  "a second clone with its own environment and empty work directory replays the export")
    with tarfile.open(run.evidence / "example-export.tar", "w") as tar:
        def plain(info: tarfile.TarInfo) -> tarfile.TarInfo:
            info.mtime, info.uid, info.gid, info.uname, info.gname = 0, 0, 0, "", ""
            return info
        tar.add(base / "export", "export", filter=plain)


def _fresh_replay(run: Run, export: Path, id: str, detail: str) -> None:
    other = run.ws / "replayer"
    if not other.is_dir():
        run.cmd("replayer-clone", ["git", "clone", "--quiet", "--no-local", run.refuto, other], run.ws)
        run.cmd("replayer-checkout", ["git", "-C", other, "checkout", "--quiet", REG["repositories"]["refuto"]["commit"]], run.ws)
        run.cmd("replayer-sync", ["uv", "sync", "--locked"], other, 900)
    count = len(list(run.ws.glob("replay-*")))
    fresh = run.ws / f"replay-{count}"
    shutil.copytree(export, fresh / "export")
    got = run.cmd(id.replace(".", "-"), [*run.uv(other, "refuto"), "replay", fresh / "export"], fresh, 1800,
                  REFUTO_STAGE0_WORK=str(fresh / "stage0"))
    counts = _replay_counts(run.out(stream="stderr") + "\n" + run.out())
    run.check(id, "certificate-validity", "TIMEOUT" if got.timed_out else
              got.exit == 0 and counts == REG["example"]["expected_replay"], detail,
              expected=REG["example"]["expected_replay"], observed=counts)


def _lean_file(run: Run, name: str, project: Path, text: str, packages: Path | None = None) -> tuple[Command, str]:
    source = project / f"Rlt{len(run.commands)}.lean"
    source.write_text(text)
    got = run.cmd(name, run.sandbox(project, "lake", "env", "lean", f"/w/{source.name}", packages=packages), run.ws, 900)
    source.replace(run.evidence / "commands" / f"{len(run.commands):03d}-{name}" / "input.lean")
    return got, run.out()


def certificates(run: Run) -> None:
    """Check each certificate with plain Lean, against goals written by hand, without running any Refuto code."""
    base = run.ws / "example"
    original = base / "fixture" / "minimal"
    edited = run.ws / "edited"
    shutil.copytree(original, edited, ignore=shutil.ignore_patterns(".lake"))
    recipe = tomllib.loads((base / "fixture" / "edits" / "minimal.toml").read_text())
    [edit] = recipe["mutation"]["edit"]
    defs = edited / "Minimal" / "Defs.lean"
    before = defs.read_text()
    defs.write_text(subprocess.run(["sed", "--sandbox", edit["sed"]], input=before, capture_output=True, text=True,
                                   check=True).stdout)
    run.check("certificates.edit", "artifact-integrity", defs.read_text() != before, "the recorded edit changes the definition")
    run.exits("certificates.edited-build", "kernel-acceptance",
              run.cmd("edited-build", run.sandbox(edited, "lake", "build"), run.ws), 0,
              "the project still builds after the edit, so its published proofs survive")
    for name, project in (("original", original), ("edited", edited)):
        run.exits(f"certificates.leanchecker-{name}", "kernel-acceptance",
                  run.cmd(f"leanchecker-{name}", run.sandbox(project, "lake", "env", "leanchecker", "Minimal.Solution"), run.ws),
                  0, "leanchecker replays the compiled solution module through Lean's kernel")
        got, text = _lean_file(run, f"facts-{name}", project, (HERE / "goals" / f"{name.capitalize()}.lean").read_text())
        clean = got.exit == 0 and "sorryAx" not in text and "error" not in text
        run.check(f"certificates.facts-{name}", "goal-correspondence", clean,
                  "hand-written statements about the project hold", observed=text.splitlines())
    goals = json.loads((HERE / "goals" / "goals.json").read_text())
    summary = json.loads((run.evidence / "example-summary.json").read_text())
    replayed = 0
    for row in summary:
        side = "edited" if row["edit"] else "original"
        [goal] = [g["goal"] for g in goals[side] if (g["subject"], g["verdict"]) == (row["subject"], row["verdict"])]
        [path] = [p for p in (base / "run" / "subjects").rglob(Path(row["certificate"]).name)
                  if p.as_posix().endswith(row["certificate"]) and "recheck" not in p.parts
                  and ("prove" in p.parts or p.name != "Batch.lean")]
        source = path.read_text()
        got, first = _lean_file(run, f"certificate-{side}", edited if row["edit"] else original, source)
        accepted = [line.removeprefix(MARK).split("\t") for line in first.splitlines() if line.startswith(MARK)]
        name = accepted[0][0] if accepted else "?"
        axioms = [line for line in first.splitlines() if line.startswith(f"'{name}' ")]
        standard = len(axioms) == 1 and (
            axioms[0].endswith("does not depend on any axioms") or
            set(axioms[0].partition("[")[2].rstrip("]").split(", ")) <= STANDARD_AXIOMS)
        label = f"{row['target'].rpartition(':')[2]}/{row['subject']}/{row['verdict']}"
        run.check(f"certificates.kernel[{label}]", "kernel-acceptance",
                  got.exit == 0 and accepted == [[name, "true"]] and standard,
                  "plain Lean accepts the certificate under the standard axioms", observed=axioms)
        got, text = _lean_file(run, f"goal-{side}", edited if row["edit"] else original,
                               f"{source}\n\ntheorem Rlt.goal : {goal} := @{name}\n#print axioms Rlt.goal\n")
        bound = [line for line in text.splitlines() if line.startswith("'Rlt.goal' ")]
        ok = got.exit == 0 and len(bound) == 1 and "sorryAx" not in bound[0]
        replayed += ok
        run.check(f"certificates.goal[{label}]", "goal-correspondence", ok,
                  "the certificate proves the goal written by hand for this row", expected=goal, observed=bound)
    run.check("certificates.count", "coverage", replayed == len(summary) == 12, "every certificate was checked this way",
              expected=12, observed=replayed)


def sealed(run: Run) -> None:
    """Compare with, and replay, the evidence sealed in the repository, when this checkout holds it."""
    store = HERE / "evidence"
    if not (store / "example-export.tar").is_file():
        run.check("sealed.present", "coverage", "UNSUPPORTED", "this checkout holds no sealed evidence yet", required=False)
        return
    bad = [line for line in (HERE / "MANIFEST.sha256").read_text().splitlines()
           if not (HERE / line[66:]).is_file() or sha256(HERE / line[66:]) != line[:64]]
    run.check("sealed.manifest", "artifact-integrity", not bad, "every file matches the sealed manifest", observed=bad)
    theirs = json.loads((store / "example-summary.json").read_text())
    ours = json.loads((run.evidence / "example-summary.json").read_text())
    run.check("sealed.summary", "certificate-validity", theirs == ours,
              "this run found the same rows, axioms and certificate keys as the sealed run")
    place = run.ws / "sealed"
    with tarfile.open(store / "example-export.tar") as tar:
        tar.extractall(place, filter="data")
    _fresh_replay(run, place / "export", "sealed.replay", "the sealed certificates replay on this host")


def _sums(run: Run, name: str) -> None:
    root = run.ws / "baseline" / name
    rows = [line.split("  ", 1) for line in (root / "SHA256SUMS").read_text().splitlines() if line]
    bad = [path for digest, path in rows if sha256(root / path) != digest]
    tracked = set(git(root, "ls-files")[1].decode().splitlines())
    listed = {path for _, path in rows}
    data = [path for path in tracked - listed if path.startswith(
        ("labels/", "builds/", "archive/", "developments/", "snapshots/", "witnesses/", "references/"))]
    run.check(f"{name}.checksums", "artifact-integrity", not bad and len(listed) == len(rows) and not data,
              f"{len(rows)} listed digests match and no tracked dataset file is unlisted", observed={"bad": bad, "unlisted": data})
    run.facts[f"{name}_files_outside_checksums"] = sorted(tracked - listed)


def _dev(run: Run, name: str) -> None:
    root = run.ws / "baseline" / name
    run.exits(f"{name}.sync", "execution", run.cmd(f"{name}-sync", ["uv", "sync", "--locked"], root, 900), 0, "locked install")
    got = run.cmd(f"{name}-verify", ["uv", "run", "--locked", name, "verify", "--json"], root)
    if run.exits(f"{name}.verify", "artifact-integrity", got, 0, f"`{name} verify` (upstream's own integrity check)"):
        run.facts[f"{name}_verify"] = json.loads(run.out())
    run.exits(f"{name}.mypy", "execution", run.cmd(f"{name}-mypy", ["uv", "run", "--locked", "mypy"], root), 0, "mypy")
    run.exits(f"{name}.pytest", "execution", run.cmd(
        f"{name}-pytest", ["uv", "run", "--locked", "python", "-m", "pytest", "-q", "-rs", "-p", "no:cacheprovider"], root), 0, "tests")


def corrigenda(run: Run) -> None:
    spec, root = REG["corrigenda"], run.ws / "baseline" / "corrigenda"
    _dev(run, "corrigenda")
    got = run.cmd("corrigenda-list", ["uv", "run", "--locked", "corrigenda", "list", "--denominator", "in", "--json"], root)
    listed = json.loads(run.out())
    run.check("corrigenda.list", "coverage", got.exit == 0 and len(listed) == 144, "the CLI lists the scored items",
              expected=144, observed=len(listed))
    _sums(run, "corrigenda")
    run.check("corrigenda.selection", "artifact-integrity", sha256(root / "selection.json") == spec["selection_sha256"],
              "selection.json has the published digest")
    selection = json.loads((root / "selection.json").read_text())
    labels = {int(path.stem): json.loads(path.read_text()) for path in (root / "labels" / "out").glob("*.json")}
    numbers = {group: [row["number"] for row in selection[group]] for group in ("main", "early", "pilot")}
    counts = {group: dict(Counter(labels[n]["denominator"] for n in numbers[group])) for group in ("main", "early")}
    run.check("corrigenda.counts", "coverage", all(counts[g] == spec[g] for g in counts),
              "independent recount: 220 held out, 144 scored, 76 excluded (65 out_sorry, 11 out_no_meaning_change)",
              expected={g: spec[g] for g in counts}, observed=counts)
    everything = [n for group in numbers.values() for n in group]
    run.check("corrigenda.disjoint", "coverage", len(set(everything)) == len(everything) == 240
              and not set(numbers["main"] + numbers["early"]) & set(selection["exposed"]),
              "the main, early and pilot splits are disjoint and no held-out item is in the exposed list")
    # Upstream's rule (labels/prompt.md): out_sorry means every affected theorem's old statement contains sorry.
    outside = {n: label for n, label in labels.items() if label["denominator"] == "out_sorry"}
    flagged = {n for n, label in outside.items() if any(d["old_statement_has_sorry"] for d in label["declarations"])}
    vacuous = sorted(n for n in outside if n not in flagged
                     and not any(d["affected_theorems"] for d in outside[n]["declarations"]))
    run.facts["corrigenda_out_sorry"] = {"flagged_theorem": len(flagged), "vacuous": vacuous, "through_a_definition":
                                         sorted(set(outside) - flagged - set(vacuous))}
    run.check("corrigenda.exclusions", "coverage", (len(outside), len(flagged), vacuous) == (65, 58, [1220, 5829]),
              "out_sorry splits into 58 flagged theorems, 5 changed definitions and 2 items with no affected theorem in the file",
              expected=[65, 58, [1220, 5829]], observed=[len(outside), len(flagged), vacuous])
    builds = {name: Counter(line.split("\t")[2] for line in (root / "builds" / f"{name}-build.tsv").read_text().splitlines())
              for name in ("heldout", "after", "pilot")}
    run.check("corrigenda.recorded-builds", "artifact-integrity",
              {k: dict(v) for k, v in builds.items()} == {"heldout": {"0": 220}, "after": {"0": 144}, "pilot": {"0": 20}},
              "upstream's build records all say exit 0 (recorded by upstream, not rebuilt here)")
    bundle = run.ws / "downloads" / "formal-conjectures.bundle"
    if not run.check("corrigenda.bundle", "artifact-integrity", fetch(spec["bundle"], spec["bundle_sha256"], bundle),
                     "the release bundle has the digest pinned in the source"):
        return
    source = run.ws / "formal-conjectures.git"
    run.cmd("bundle-clone", ["git", "clone", "--quiet", "--bare", bundle, source], run.ws)
    frame = {row["number"]: row for row in json.loads((root / "frame.json").read_text())}
    problems: dict[str, list[int]] = {k: [] for k in ("parent", "merge", "diff", "toolchain", "path")}
    for row in [*selection["main"], *selection["early"]]:
        n, old, new = row["number"], row["before"], row["after"]
        tests = {"parent": git(source, "rev-parse", f"{new}^1")[1].decode().strip() == old,
                 "merge": frame[n]["mergeCommit"]["oid"] == new,
                 "diff": _body(git(source, "diff", old, new)[1]) == _body((root / "labels" / "pr" / str(n) / "full.diff").read_bytes()),
                 "toolchain": git(source, "show", f"{old}:lean-toolchain")[1].decode().strip().endswith(f":{row['toolchain']}"),
                 "path": row["file"] in git(source, "-c", "core.quotepath=off", "diff", "--name-only", old, new)[1].decode().splitlines()}
        for key, ok in tests.items():
            if not ok:
                problems[key].append(n)
    run.check("corrigenda.provenance", "provenance", not any(problems.values()),
              "for all 220 items the upstream history gives the recorded parent, merge commit, toolchain, path and diff",
              observed=problems)
    got = run.cmd("corrigenda-review", ["uv", "run", "--locked", "corrigenda", "review", "--scope", "all", "--json"], root, 600,
                  CORRIGENDA_UPSTREAM_REPO=str(source))
    review = json.loads(run.out()) if got.exit == 0 else {}
    run.check("corrigenda.review", "artifact-integrity", review.get("items_checked") == 220 and not any(
        review[key] for key in ("sorry_mismatches", "denominator_mismatches", "affected_theorem_lookup_failures")),
              "upstream's mechanical review re-derives every sorry flag and exclusion from the sources",
              observed={key: review.get(key) for key in ("items_checked", "declarations_checked")})
    old = json.loads((root / "labels" / "pr" / "5829" / "item.json").read_text())["before"]
    text = git(source, "show", f"{old}:FormalConjectures/ErdosProblems/1105.lean")[1].decode()
    slots = [line for line in text.splitlines() if line.startswith("theorem ")]
    run.check("findings.F-005", "finding", len(slots) == 2 and all("answer(True)" in line for line in slots)
              and "antiRamseyNum" in text and "answer(sorry)" not in text,
              "item 5829 is excluded as out_sorry, though two theorems in another file use the changed definition and their "
              "statements contain no sorry", required=False, observed=slots)
    item = spec["smoke_item"]
    for side in ("before", "after"):
        place = run.ws / f"corrigenda-{item}-{side}"
        got = run.cmd(f"corrigenda-checkout-{side}", [
            "uv", "run", "--locked", "corrigenda", "checkout", str(item), "--at", side, "-w", place, "--no-build"], root, 600,
            CORRIGENDA_UPSTREAM_REPO=str(source), CORRIGENDA_CACHE_DIR=str(run.ws / "corrigenda-cache"))
        [row] = [r for r in selection["early"] + selection["main"] if r["number"] == item]
        same = got.exit == 0 and (place / row["file"]).read_bytes() == git(source, "show", f"{row[side]}:{row['file']}")[1]
        run.check(f"corrigenda.checkout-{side}", "provenance", same and not (place / ".git").exists(),
                  f"item {item} is materialized at its {side} commit without history")
    needs = (run.ws / f"corrigenda-{item}-before" / "FormalConjectures" / "Util" / "ProblemImports.lean").read_text()
    run.check(f"corrigenda.build-{item}", "coverage", "UNSUPPORTED",
              "not built: its imports need all of Mathlib at Lean v4.17.0, which the resource policy rules out",
              required=False, observed="import Mathlib" in needs.splitlines())


def _body(diff: bytes) -> list[bytes]:
    return [line for line in diff.rstrip(b"\n").split(b"\n") if not line.startswith((b"index ", b"diff --git "))]


def _helpers(text: str) -> bool:
    """Does a witness use a Refuto.Stage0 declaration other than its own name, Refuto.Stage0.Mutant.*?"""
    return any(not piece.startswith("Mutant") for piece in text.split("Refuto.Stage0.")[1:])


def errata(run: Run) -> None:
    spec, root = REG["errata"], run.ws / "baseline" / "errata"
    _dev(run, "errata")
    got = run.cmd("errata-list", ["uv", "run", "--locked", "errata", "list", "--split", "evaluation", "--json"], root)
    run.check("errata.list", "coverage", got.exit == 0 and len(json.loads(run.out())) == 77, "69 edits and 8 controls",
              expected=77, observed=len(json.loads(run.out())))
    _sums(run, "errata")
    selection = json.loads((root / "selection.json").read_text())
    items = selection["items"]
    planted = [item for item in items if item["source"] != "identity"]
    counts = {"planted": len(planted), "controls": len(items) - len(planted),
              "calibration_planted": sum(item["split"] == "calibration" for item in planted),
              "evaluation_planted": sum(item["split"] == "evaluation" for item in planted),
              "evaluation_categories": dict(Counter(item["category"] for item in planted if item["split"] == "evaluation"))}
    run.check("errata.counts", "coverage", all(spec[key] == value for key, value in counts.items()),
              "independent recount of edits, controls and evaluation categories",
              expected={key: spec[key] for key in counts}, observed=counts)
    run.facts["errata_calibration_categories"] = dict(Counter(i["category"] for i in items if i["split"] == "calibration"))
    inert, drift = [], []
    for item in planted:
        [dev] = [d for d in selection["developments"] if d["name"] == item["development"]]
        text = (root / dev["snapshot_file"]).read_text()
        got_sed = subprocess.run(["sed", "--sandbox", item["sed"]], input=text, capture_output=True, text=True)
        if got_sed.returncode or got_sed.stdout == text:
            inert.append(item["edit_id"])
        folder = root / "developments" / ("generated" if item["source"] == "generated" else "")
        table = tomllib.loads((folder / f"{item['development']}.toml").read_text())
        edits = table["mutation"]["edit"] if "mutation" in table else table["edit"]
        if [e["sed"] for e in edits if e["id"] == item["short_id"]] != [item["sed"]]:
            drift.append(item["edit_id"])
    run.check("errata.edits", "artifact-integrity", not inert and not drift,
              "every planted edit changes its snapshot and equals the edit in its development file",
              observed={"inert": inert, "drift": drift})
    witnesses = sorted((root / "witnesses").rglob("*.lean"))
    named = {item["witness_file"] for item in items if item["witness_file"]}
    present = {path.relative_to(root).as_posix() for path in (root / "witnesses").rglob("*") if path.is_file()}
    needy = [path.relative_to(root).as_posix() for path in witnesses if _helpers(path.read_text())]
    analytical = sum(item["witness_kind"] == "analytical" for item in items)
    run.check("errata.witnesses", "coverage", named == present and (len(witnesses), len(needy), analytical) ==
              (spec["lean_witnesses"], spec["witnesses_needing_external_helpers"], spec["analytical_items"]),
              "witness inventory: Lean files, those needing unpublished Refuto.Stage0 helpers, and analytical items",
              expected=[spec["lean_witnesses"], spec["witnesses_needing_external_helpers"], spec["analytical_items"]],
              observed=[len(witnesses), len(needy), analytical])
    run.facts["errata_witnesses_needing_helpers"] = needy
    run.facts["errata_witnesses_without_helpers"] = sorted(set(present) - set(needy) - {"witnesses/analytical-zeta23.md"})
    run.check("errata.witness-replay", "certificate-validity", "UNSUPPORTED",
              f"{len(needy)} witnesses cannot be replayed: their Refuto.Stage0 helper modules are not published",
              required=False, observed=len(needy))
    suites: dict[str, int] = {}
    wrong = []
    for path in sorted((root / "references").glob("*/manifest.json")):
        suite = json.loads(path.read_text())
        total = 0
        for entry in suite["entries"]:
            text = (root / entry["file"]).read_text()
            claims = [line.split()[1].rstrip(":") for line in text.splitlines() if line.startswith("theorem ")]
            total += len(claims)
            if claims != entry["claims"] or sha256(root / entry["file"]) != entry["sha256"]:
                wrong.append(entry["file"])
        suites[path.parent.name] = total
    run.check("errata.references", "artifact-integrity", not wrong and suites == spec["reference_claims"],
              "reference suites hold the claims their manifests list", expected=spec["reference_claims"],
              observed={"claims": suites, "mismatched": wrong})
    pins = tomllib.loads((root / "upstreams.toml").read_text())
    off = []
    for dev in selection["developments"]:
        pin = pins[dev["upstream"]]
        source = _upstream(run, pin)
        inside = "" if pin["lean_dir"] == "." else f"{pin['lean_dir']}/"
        blob = git(source, "show", f"{pin['commit']}:{inside}{dev['target_file']}")[1]
        chain = git(source, "show", f"{pin['commit']}:{inside}lean-toolchain")[1].decode().strip()
        if hashlib.sha256(blob).hexdigest() != dev["snapshot_sha256"] or chain != pin["toolchain"]:
            off.append(dev["name"])
    run.check("errata.provenance", "provenance", not off,
              "all 10 snapshots and toolchain pins equal the files at the pinned upstream commits", observed=off)


def _upstream(run: Run, pin: dict[str, str]) -> Path:
    place = run.ws / "upstreams" / Path(pin["repository"]).stem
    if not place.is_dir():
        run.cmd(f"upstream-{place.name}", ["git", "clone", "--quiet", "--filter=blob:none", "--no-checkout",
                                           pin["repository"], place], run.ws, 900)
    return place


def findings(run: Run) -> None:
    """Reproduce the registered findings. A check passes when the reported behaviour is seen again."""
    root, cli = run.refuto, run.uv(run.refuto, "refuto")
    got = run.cmd("f001-codex", [
        "uv", "run", "--locked", "python", "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--basetemp={run.ws / 'f001'}",
        "tests/audit/test_old_toolchains.py::test_open_statements_are_audited_and_only_a_correct_proof_counts[None]"],
        root, 1200, REFUTO_FUZZ_LEAN="1")
    logs = "\n".join(path.read_text() for path in (run.ws / "f001").rglob("subjects/*.log"))
    said = "codex is not installed; codex needs version" in logs
    run.check("findings.F-001", "finding", "TIMEOUT" if got.timed_out else got.exit == 1 and said,
              "a Lean-enabled upstream test fails, not skips, when the pinned Codex CLI is absent",
              required=False, observed={"exit": got.exit, "log names codex": said})
    place = run.ws / "f002"
    shutil.copytree(run.ws / "example" / "fixture", place)
    (place / "minimal").rename(place / "renamed")
    got = run.cmd("f002-label", [*cli, "test", "renamed", "--reference", "references.json", "--dry-run"], place)
    text = run.out(stream="stderr") + run.out()
    run.check("findings.F-002", "finding", got.exit == 2 and "no references to run" in " ".join(text.split()),
              "references bind to the project's directory name, where the guide says the Lake package name",
              required=False, observed={"exit": got.exit, "message": text.strip().splitlines()[-2:]})
    config = run.ws / "f003.toml"
    config.write_text(f'[planted]\nsample = "{run.ws}/example/fixture/edits/minimal.toml"\n'
                      f'reference = "{run.ws}/example/fixture/Reference.lean"\n')
    got = run.cmd("f003-planted", [*cli, "audit", run.ws / "example" / "fixture" / "minimal", "--config", config,
                                   "--run-dir", run.ws / "f003", "--dry-run"], run.ws)
    text = " ".join((run.out(stream="stderr") + run.out()).replace("│", " ").split())
    run.check("findings.F-003", "finding", got.exit == 2 and "requires a research extension" in text,
              "the planted-edit audit that Errata's references are written for is not in the public package",
              required=False, observed={"exit": got.exit, "message": text[-200:]})
    source = (root / "src" / "refuto" / "audit" / "subject.py").read_text()
    guide = (root / "docs" / "pipeline.md").read_text()
    run.check("findings.F-006", "finding", "SEPARATION_SECONDS: int = 900" in source
              and "loop.Budget(seconds=SEPARATION_SECONDS" in source and "The time limit `-t` applies to each search." in guide,
              "separation searches use a fixed 900 s budget although the guide says -t applies to each search", required=False)
    for name in ("corrigenda", "errata"):
        project = run.ws / "baseline" / name
        python = project / ".venv" / "bin" / "python"
        call = ("from errata.workspace import _resolve_sandbox; print(_resolve_sandbox('auto'))" if name == "errata" else
                "from corrigenda.workspace import _bwrap_usable; print('bwrap' if _bwrap_usable() else 'none')")
        got = run.cmd(f"f004-{name}", [python, "-c", call], run.ws, 60, PATH="/nonexistent")
        run.check(f"findings.F-004-{name}", "finding", got.exit == 0 and run.out().strip() == "none"
                  and not run.out(stream="stderr").strip(),
                  "with bubblewrap absent the default sandbox mode `auto` builds unsandboxed and says nothing",
                  required=False, observed=run.out().strip())


def calibration(run: Run) -> None:
    spec = REG["calibration"]
    pins = tomllib.loads((run.ws / "baseline" / "errata" / "upstreams.toml").read_text())
    pin = pins["openai-math"]
    source = _upstream(run, pin)
    base = run.ws / "calibration"
    project = base / "openai-math"  # Refuto labels a project by its directory (finding F-002)
    project.mkdir(parents=True)
    archive = subprocess.run(["git", "-C", str(source), "archive", pin["commit"], "lean/OAI/Combinatorics/SecondNeighborhood",
                              "lean/ComparatorChallenges/SeymourSecondNeighborhood.lean", "lean/lean-toolchain",
                              "lean/ComparatorChallenges/SeymourSecondNeighborhood.json"], capture_output=True, check=True,
                             env=run.env())
    subprocess.run(["tar", "-x", "--strip-components=1", "-C", str(project)], input=archive.stdout, check=True)
    for name in ("lakefile.toml", "lake-manifest.json"):
        shutil.copy(HERE / "calibration" / name, project / name)
    shutil.copy(project / "ComparatorChallenges" / "SeymourSecondNeighborhood.json", project / "comparator.json")
    modules = sorted({line.split()[-1] for path in project.rglob("*.lean") for line in path.read_text().splitlines()
                      if line.startswith("import Mathlib")})
    got = run.cmd("mathlib-slice", [run.toolchain / "bin" / "lake", "exe", "cache", "get", *modules], project, 1800,
                  PATH=f"{run.toolchain / 'bin'}:{os.environ['PATH']}")
    if not run.exits("calibration.slice", "execution", got, 0,
                     f"cached Mathlib modules for the {len(modules)} direct imports only"):
        return
    target = "OAI.Combinatorics.SecondNeighborhood.Main"
    got = run.cmd("calibration-build", run.sandbox(project, "lake", "build", target,
                                                   "ComparatorChallenges.SeymourSecondNeighborhood"), base, 1800)
    if not run.exits("calibration.control-build", "kernel-acceptance", got, 0, "the unedited development builds offline"):
        return
    axioms = f"import {target}\n#print axioms OAI.SeymourSecondNeighborhood.exists_goodVertex\n"
    got, text = _lean_file(run, "calibration-axioms", project, axioms)
    run.check("calibration.control-axioms", "kernel-acceptance", got.exit == 0 and "sorryAx" not in text,
              "the unedited main theorem uses only standard axioms", observed=text.strip())
    data = run.ws / "baseline" / "errata"
    model = Path("OAI/Combinatorics/SecondNeighborhood/Model.lean")
    selection = {item["edit_id"]: item for item in json.loads((data / "selection.json").read_text())["items"]}
    for short in spec["edits"]:
        item = selection[f"seymour/{short}"]
        copy = base / f"edit-{short}"
        shutil.copytree(project, copy, ignore=shutil.ignore_patterns(".lake"))
        (copy / ".lake" / "packages").mkdir(parents=True)
        packages = project / ".lake" / "packages"
        edited = subprocess.run(["sed", "--sandbox", item["sed"]], input=(copy / model).read_text(), capture_output=True,
                                text=True, check=True).stdout
        (copy / model).write_text(edited)
        got = run.cmd(f"edit-build-{short}", run.sandbox(copy, "lake", "build", target, packages=packages), base, 1800)
        survives = "TIMEOUT" if got.timed_out else "survives" if got.exit == 0 else "breaks"
        broken = [line for line in run.out().splitlines() if line.startswith("- ")]
        run.facts.setdefault("calibration_theorem_preservation", {})[short] = {
            "category": item["category"], "published_proof": survives, "failed_modules": broken}
        run.check(f"calibration.preservation[{short}]", "coverage", "PASS" if got.exit == 0 else
                  "TIMEOUT" if got.timed_out else "INCONCLUSIVE",
                  "does the published proof still check after the edit? A broken proof does not show the theorem false",
                  required=False, observed=survives)
        witness = (data / item["witness_file"]).read_text()
        if _helpers(witness):
            run.check(f"calibration.witness[{short}]", "certificate-validity", "UNSUPPORTED",
                      "the frozen witness needs an unpublished Refuto.Stage0 helper", required=False)
            continue
        got, text = _lean_file(run, f"witness-{short}", copy,
                               f"import OAI.Combinatorics.SecondNeighborhood.Model\n\n{witness}\n"
                               "#check @Refuto.Stage0.Mutant.proved\n#print axioms Refuto.Stage0.Mutant.proved\n", packages)
        run.check(f"calibration.witness[{short}]", "certificate-validity",
                  got.exit == 0 and "sorryAx" not in text and "depend" in text,
                  "the frozen witness checks against the edited definition (only an import line was added)",
                  observed=text.strip().splitlines())


def calibration_audit(run: Run) -> None:
    spec, base, data = REG["calibration"], run.ws / "calibration", run.ws / "baseline" / "errata"
    target = "OAI.Combinatorics.SecondNeighborhood.Main"
    selection = {item["edit_id"]: item for item in json.loads((data / "selection.json").read_text())["items"]}
    reference = (data / "references" / "v1-claude-blind-56" / "seymour.lean").read_text()
    adapted = reference.replace("import OAI.Combinatorics.SecondNeighborhood.Model\n",
                                "import ComparatorChallenges.SeymourSecondNeighborhood\n")
    changed = [pair for pair in zip(reference.splitlines(), adapted.splitlines(), strict=True) if pair[0] != pair[1]]
    run.check("calibration.reference", "artifact-integrity", len(changed) == 1,
              "the frozen reference is used with one import line changed (finding F-003)", observed=changed)
    (base / "Seymour.lean").write_text(adapted)
    for name in ("references.json", "seymour.toml"):
        shutil.copy(HERE / "calibration" / name, base / name)
    recipe = {e["id"]: e["sed"] for e in tomllib.loads((base / "seymour.toml").read_text())["mutation"]["edit"]}
    run.check("calibration.recipe", "artifact-integrity", recipe == {e: selection[f"seymour/{e}"]["sed"] for e in spec["audit_edits"]},
              "the recipe's edits are the frozen Errata edits")
    cli = run.uv(run.refuto, "refuto")
    got = run.cmd("calibration-test", [
        *cli, "test", "openai-math", "--target", f"{target}:OAI.SeymourSecondNeighborhood.exists_goodVertex", "--reference",
        "references.json", "--edits", "seymour.toml", "--run-dir", base / "run", "--jobs", str(spec["jobs"]), "-t",
        f"{spec['seconds_per_search']}s"], base, 5400)
    if got.timed_out:
        run.check("calibration.test", "execution", "TIMEOUT", "bounded audit", required=False)
        return
    run.check("calibration.test", "execution", got.exit in (0, 1, 3), "the bounded audit ends with a verdict, not a tool failure",
              observed=got.exit)
    run.cmd("calibration-result", [*cli, "result", base / "run", "--json"], base)
    summary = json.loads(run.out())
    (run.evidence / "calibration-summary.json").write_text(json.dumps(
        {"exit_code": summary["exit_code"], "reasons": [r["message"] for r in summary["reasons"]], "rows": _normal(summary),
         "edits": summary["edits"]}, indent=1, ensure_ascii=False) + "\n")
    alarms = [row for row in summary["rows"] if row["blocking"] and row["edit"] is None]
    run.check("calibration.false-alarms", "coverage", not alarms, "no blocking finding was raised on the unedited control",
              observed=[[row["subject"], row["verdict"]] for row in alarms])
    for row in summary["rows"]:
        if row["kind"] == "bounded":
            run.check(f"calibration.search[{row['subject']}]", "coverage", "INCONCLUSIVE",
                      "the search stopped at its budget without a counterexample; this does not show the definition correct",
                      required=False, observed=row["reason"])
    for short in spec["audit_edits"]:
        [record] = [edit for edit in summary["edits"] if edit["edit"] == short]
        hits = sorted({row["subject"] for row in summary["rows"] if row["edit"] == short and row["verdict"] == "separation"})
        gone = record["separations"] == ["not-surviving"]
        run.check(f"calibration.edit[{short}]", "coverage", "PASS" if hits else "UNSUPPORTED" if gone else "INCONCLUSIVE",
                  "separated by the frozen reference" if hits else
                  "no search ran: the edit breaks the published proof, so it cannot separate under the module theory" if gone else
                  "the search ended without a separation certificate; this is not evidence of no defect", required=False,
                  observed={"category": selection[f"seymour/{short}"]["category"], "separated": hits,
                            "status": record["separations"], "stopped_at": record["details"]})
    got = run.cmd("calibration-replay", [*cli, "replay", base / "run", "--jobs", str(spec["jobs"])], base, 3600)
    counts = _replay_counts(run.out(stream="stderr") + "\n" + run.out())
    clean = got.exit == 0 and counts.get("failed") == 0 and counts.get("unsupported") == 0
    run.check("calibration.replay", "certificate-validity", "TIMEOUT" if got.timed_out else "FAIL" if not clean else
              "PASS" if counts["checked"] else "INCONCLUSIVE",
              "replay of the calibration certificates; with none to check, it says nothing", required=False, observed=counts)


def untouched(run: Run) -> None:
    for name, repo in REG["repositories"].items():
        path = run.ws / "baseline" / name
        if path.is_dir():
            state = git(path, "status", "--porcelain")[1].decode()
            head = git(path, "rev-parse", "HEAD^{tree}")[1].decode().strip()
            run.check(f"{name}.untouched", "identity", not state and head == repo["tree"],
                      "the baseline checkout is unmodified after every stage", observed=state.splitlines())


def seal(run: Run, stages: Sequence[str], started: float, free: int) -> int:
    required = [check for check in run.checks if check.required]
    status = 1 if any(c.status == "FAIL" for c in required) else 3 if any(c.status != "PASS" for c in required) else 0
    candidate = git(HERE, "rev-parse", "HEAD")[1].decode().strip()
    dirty = [line for line in git(HERE, "status", "--porcelain", "--", ".")[1].decode().splitlines()]
    entries = {(info.st_dev, info.st_ino): info.st_blocks * 512 for path in run.ws.rglob("*") if (info := path.lstat())}
    used = sum(entries.values())  # each hard-linked file once
    results = {"schema": "rlt-refuto-001a/results/1", "milestone": REG["milestone"], "candidate_commit": candidate,
               "candidate_modified": dirty, "registration_sha256": sha256(HERE / "registration.json"),
               "harness_sha256": sha256(Path(__file__)), "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)),
               "seconds": round(time.time() - started), "stages": list(stages), "exit": status,
               "counts": {"required": dict(Counter(c.status for c in required)),
                          "not_required": dict(Counter(c.status for c in run.checks if not c.required))},
               "resources": {"disk_free_before_mb": free, "disk_free_after_mb": shutil.disk_usage(run.ws).free >> 20,
                             "disk_peak_mb": max(0, free - (run.least_free >> 20)), "workspace_mb": used >> 20, "peak_rss_mb": max((c.peak_rss_mb for c in run.commands), default=0)},
               "facts": run.facts, "checks": [asdict(c) for c in run.checks], "commands": [asdict(c) for c in run.commands]}
    (run.evidence / "results.json").write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n")
    rows = [f"{sha256(path)}  {path.relative_to(run.evidence).as_posix()}" for path in sorted(run.evidence.rglob("*"))
            if path.is_file() and path.name != "RUN-MANIFEST.sha256"]
    (run.evidence / "RUN-MANIFEST.sha256").write_text("\n".join(rows) + "\n")
    print(f"\nrequired {results['counts']['required']}  other {results['counts']['not_required']}")
    print(f"peak memory {results['resources']['peak_rss_mb']} MB, workspace {used >> 20} MB, {results['seconds']}s")
    print(f"evidence: {run.evidence}\nmanifest sha256: {sha256(run.evidence / 'RUN-MANIFEST.sha256')}\nexit {status}")
    return status


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("workspace", type=Path, help="a directory that does not exist yet")
    parser.add_argument("--calibration", action="store_true", help="also run the seymour calibration (about 4 GB more disk)")
    parser.add_argument("--stages", nargs="+", choices=STAGES, help="run only these stages (for diagnosis)")
    options = parser.parse_args()
    ws: Path = options.workspace.absolute()
    if ws.exists():
        parser.error(f"{ws} exists; give a fresh workspace")
    stages = options.stages or [*DEFAULT_STAGES, *(["calibration", "calibration-audit"] if options.calibration else [])]
    needed = 12_000 if "calibration" in stages else 7_000
    ws.mkdir(parents=True)
    free = shutil.disk_usage(ws).free >> 20
    if free < needed:
        parser.error(f"{free} MB free; {needed} MB needed")
    run = Run(ws, ws / "evidence")
    run.evidence.mkdir()
    (ws / "tmp").mkdir()
    started = time.time()
    steps: dict[str, Callable[[Run], None]] = {
        "host": host, "identity": identity, "refuto": refuto, "example": example, "certificates": certificates,
        "sealed": sealed, "corrigenda": corrigenda, "errata": errata, "findings": findings, "calibration": calibration,
        "calibration-audit": calibration_audit}
    for stage in stages:
        print(f"\n== {stage}", flush=True)
        try:
            steps[stage](run)
        except (AssertionError, KeyError, ValueError, OSError, subprocess.SubprocessError) as error:
            run.check(f"{stage}.completed", "execution", "INCONCLUSIVE", f"the stage stopped: {type(error).__name__}: {error}")
    untouched(run)
    return seal(run, stages, started, free)


if __name__ == "__main__":
    sys.exit(main())
