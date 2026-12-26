"""Pure decisions of the RLT-REFUTO-001B2 harness, kept apart so that `test_b2.py` can check them."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

type Outcome = Literal["ACCEPTED", "REJECTED", "INCONCLUSIVE", "TIMEOUT"]

SKIPPED: tuple[str, ...] = ("certificate.", "host.", "harness.", "identity.")
KEPT: str = "identity.untouched-"


def replay_outcome(exit: int | None, output: str, reason: str | None, key: str = "") -> Outcome:
    """What one `refuto replay` showed. Only a rejection for the registered reason counts as one."""
    if exit is None:
        return "TIMEOUT"
    if exit == 0:
        return "ACCEPTED"
    if exit != 1 or "Traceback (most recent call last)" in output or reason is None:
        return "INCONCLUSIVE"
    if any(reason in line and key in line for line in output.splitlines()):
        return "REJECTED"
    return "INCONCLUSIVE"


def expected(value: int | str) -> str:
    """A registered replay result: an exit status, or an outcome by name."""
    return value if isinstance(value, str) else "ACCEPTED" if value == 0 else "REJECTED"


def script_replays(output: str) -> dict[str, int]:
    """The replay statuses that the original script printed, which its own exit status hides."""
    found: dict[str, int] = {}
    part = None
    for line in output.splitlines():
        if line.startswith("== "):
            part = {"== replay of the untouched run": "untouched", "== replay of the altered run": "altered"}.get(line)
        elif part is not None and line.startswith("exit ") and line[5:].isdecimal():
            if part in found:
                raise ValueError(f"two statuses for the {part} run")
            found[part] = int(line[5:])
    return found


@dataclass(frozen=True)
class Difference:
    id: str
    history: str | None
    now: str | None
    allowed: str | None  # why the registration allows it


def differences(history: Mapping[str, str], now: Mapping[str, str], changed: Mapping[str, Mapping[str, Any]],
                may_differ: Mapping[str, str]) -> list[Difference]:
    """Every registered 001B1 outcome that is not the same now, and every registered change that did not happen."""
    def compared(id: str) -> bool:
        return id.startswith(KEPT) or not id.startswith(SKIPPED)

    rows: list[Difference] = []
    for id in sorted(history.keys() | now.keys()):
        if not compared(id):
            continue
        old, new = history.get(id), now.get(id)
        if id in changed:
            as_registered = (old, new) == (changed[id]["history"], changed[id]["now"])
            rows.append(Difference(id, old, new, str(changed[id]["why"]) if as_registered else None))
        elif old != new:
            searched = id in may_differ and {old, new} <= {"PASS", "INCONCLUSIVE"}
            rows.append(Difference(id, old, new, may_differ[id] if searched else None))
    return rows


def number_for(recorded: str, choices: Sequence[int]) -> int:
    """The first registered number other than the one in a recorded assignment such as `[["n", "4:ℕ"]]`."""
    return next(choice for choice in choices if f'"{choice}:ℕ"' not in recorded)
