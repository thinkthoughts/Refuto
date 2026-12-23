"""Pure decisions of the RLT-REFUTO-001B1 harness, kept apart so that `test_harness.py` can check them."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Literal

type CodexCause = Literal["passed", "codex-absent", "codex-version", "codex-incomplete", "unexplained"]
type Tamper = Literal["weakened", "sorry", "extra-axiom"]

AXIOMS_LINE: str = "\n#print axioms"


def codex_cause(passed: bool, logs: str) -> CodexCause:
    """Why upstream's Codex-dependent test ended as it did (finding F-001)."""
    if passed:
        return "passed"
    if "codex is not installed; codex needs version" in logs:
        return "codex-absent"
    if "unsupported CLI version 'codex-cli " in logs and "; expected " in logs:
        return "codex-version"
    if "codex-code-mode-host" in logs:
        return "codex-incomplete"
    return "unexplained"


def suite_verdict(failed: Sequence[str], known: str, reruns: Sequence[bool], wanted: int) -> bool:
    """The registered rule for the default suite: only `known` may fail, and then every isolated rerun must pass."""
    if not failed:
        return True
    return list(failed) == [known] and len(reruns) == wanted and all(reruns)


def edit_status(id: str, label: str, faithful: Sequence[str], discrepancies: Sequence[str]) -> str:
    """The acceptance status of one searched edit. Only a certificate or a registered control is ever PASS."""
    if label == "detected":
        return "FAIL" if id in faithful else "PASS"
    if label == "undetected":
        return "PASS" if id in faithful else "INCONCLUSIVE"
    return "INCONCLUSIVE" if id in (*faithful, *discrepancies) else "FAIL"


def tampered(text: str, how: Tamper) -> str:
    """A well-formed certificate file with the same name and reports, but another claim or another proof."""
    end = text.index(AXIOMS_LINE)
    claim = text.rindex(" : (type_of%", 0, end)
    line = text.index("\n", claim)
    if how == "weakened":
        return f"{text[:claim]} : True := trivial\n{text[end:]}"
    if how == "sorry":
        return f"{text[:line]}\n  sorry\n{text[end:]}"
    start = text.rindex("set_option maxHeartbeats", 0, claim)
    return f"{text[:start]}axiom rltCheat : False\n\n{text[start:line]}\n  exact fun _ => rltCheat\n{text[end:]}"


def statement(probe: str) -> tuple[str, dict[str, str]] | None:
    """The `rlt_statement` output of one theorem: its type, and the content of each project constant it reaches."""
    rows = [line.split("\t", 2) for line in probe.splitlines() if line.startswith("rlt.")]
    types = [row[1] for row in rows if row[0] == "rlt.statement"]
    if len(types) != 1:
        return None
    return types[0], {row[1]: row[2] for row in rows if row[0] == "rlt.constant"}


def moved(before: Mapping[str, str], after: Mapping[str, str]) -> list[str]:
    """The constants whose content differs between two builds."""
    return sorted(name for name in before.keys() | after.keys() if before.get(name) != after.get(name))
