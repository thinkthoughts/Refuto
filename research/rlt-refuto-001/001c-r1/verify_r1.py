#!/usr/bin/env python3
"""RLT-REFUTO-001C-R1: the sealed 001C harness with a portable sparse checkout (amendment 002). Nothing else changes."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

HERE: Path = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "001c" / "harness"))

import verify  # noqa: E402

AMENDMENT: dict[str, Any] = json.loads((HERE / "amendment-002.json").read_text())
PATTERNS: list[str] = AMENDMENT["change"]["sparse_patterns"]


def checkout(run: verify.Run, project: Path) -> str | None:
    """Check out the registered paths without relying on any Git default. Returns the step that failed."""
    pin, limit = verify.REG["development"], verify.REG["resources"]["provision_timeout_seconds"]
    project.mkdir(parents=True)
    before: list[tuple[str, list[str | Path]]] = [
        ("up-init", ["git", "init", "--quiet"]),
        ("up-remote", ["git", "remote", "add", "origin", pin["repository"]]),
        ("up-sparse-on", ["git", "config", "core.sparseCheckout", "true"]),
        ("up-sparse-exact", ["git", "config", "core.sparseCheckoutCone", "false"])]
    after: list[tuple[str, list[str | Path]]] = [
        ("up-fetch", ["git", "fetch", "--quiet", "--depth", "1", "--filter=blob:none", "origin", pin["commit"]]),
        ("up-checkout", ["git", "checkout", "--quiet", "--detach", pin["commit"]])]
    for name, argv in before:
        if run.cmd(name, argv, project, limit)[0] != 0:
            return name
    patterns = project / ".git" / "info" / "sparse-checkout"
    patterns.parent.mkdir(exist_ok=True)
    patterns.write_text("".join(f"{pattern}\n" for pattern in PATTERNS))
    for name, argv in after:
        if run.cmd(name, argv, project, limit)[0] != 0:
            return name
    return None


def missing(run: verify.Run, project: Path) -> list[str]:
    """The preflight: files of the pinned commit at the registered paths that are absent from the checkout."""
    absent: list[str] = []
    for pattern in PATTERNS:
        path = pattern.strip("/")
        code, out = run.cmd("preflight", ["git", "ls-tree", "-r", "--name-only", "HEAD", path], project)
        names = out.decode().splitlines()
        absent += [path] if code != 0 or not names else [name for name in names if not (project / name).is_file()]
    return absent


def provision(run: verify.Run) -> Path | None:
    pin, limit = verify.REG["development"], verify.REG["resources"]["provision_timeout_seconds"]
    root = run.ws / "up"
    project = root / pin["workspace"]
    run.facts["r1"] = {"amendment_sha256": verify.digest((HERE / "amendment-002.json").read_bytes()),
                       "harness_sha256": verify.digest(Path(__file__).read_bytes()),
                       "git": run.cmd("git-version", ["git", "--version"], run.ws)[1].decode().strip()}
    failed = checkout(run, project)
    if failed is not None:
        run.check("replay.provision", "BLOCKED", f"{failed} failed")
        return None
    absent = missing(run, project)
    if absent:
        run.check("replay.provision", "BLOCKED", "preflight: required files are missing from the checkout; Lake was not run", [], absent)
        return None
    print("[READY] preflight: every required file is present", flush=True)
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
    run.facts["lean"] = run.cmd("lean-version", ["lake", "env", "lean", "--version"], lean)[1].decode().strip()
    run.check("replay.provision", [head, toolchain, dirty] == [pin["commit"], pin["toolchain"], []],
              "the pinned upstream commit, clean, with its own toolchain and cached Mathlib for the target's imports",
              [pin["commit"], pin["toolchain"], []], [head, toolchain, dirty])
    return root


verify.provision = provision

if __name__ == "__main__":
    sys.exit(verify.main())
