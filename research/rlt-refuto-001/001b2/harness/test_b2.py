"""Regression controls for the 001B2 harness: outcomes, forgeries, comparison and start-up."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from collections.abc import Sequence
from pathlib import Path

import decide
import forge

HERE: Path = Path(__file__).resolve().parent
NEEDED: tuple[str, ...] = ("bash", "git", "uv", "bwrap", "sed", "tar", "df", "sha256sum", "python3")
REFERENCE: str = "theorem even : ∀ n : Nat, E n := sorry"


def certificate(name: str, claim: str, step: str) -> str:
    return (f"import Lean\nimport P\n\n/- `#print axioms` decides -/\nset_option maxHeartbeats 9 in\nmacro x\n\n{REFERENCE}\n\n"
            f"set_option maxHeartbeats 300000 in\ntheorem C.{name} : (type_of% @{claim}) → False := by\n  intro h\n"
            f"  have hc := {step}\n  decide\n\n#print axioms C.{name}\n\n-- kernel report\n")


ONE: str = certificate("c1", "even", "h (n := (7 : ℕ))")
TWO: str = certificate("c2", "odd", "h")


class Outcomes(unittest.TestCase):
    def test_only_the_registered_reason_is_a_rejection(self) -> None:
        good = "run: edit e: certificate k1 replayed as error: wrong goal"
        cases = [(0, "", "wrong goal", "ACCEPTED"), (1, good, "wrong goal", "REJECTED"), (1, good, "other", "INCONCLUSIVE"),
                 (1, good.replace("k1", "k2"), "wrong goal", "INCONCLUSIVE"), (1, good, None, "INCONCLUSIVE"),
                 (1, f"Traceback (most recent call last):\n{good}", "wrong goal", "INCONCLUSIVE"),
                 (2, good, "wrong goal", "INCONCLUSIVE"), (125, good, "wrong goal", "INCONCLUSIVE"),
                 (-9, good, "wrong goal", "INCONCLUSIVE"), (None, good, "wrong goal", "TIMEOUT")]
        for exit, output, reason, outcome in cases:
            self.assertEqual(decide.replay_outcome(exit, output, reason, "k1"), outcome, (exit, output, reason))

    def test_the_scripts_replays_are_read_apart_from_its_exit(self) -> None:
        text = "exit 7\n== replay of the untouched run\nok\nexit 0\n== altered certificate: x\nexit 9\n== replay of the altered run\nbad\nexit 1\n"
        self.assertEqual(decide.script_replays(text), {"untouched": 0, "altered": 1})
        self.assertEqual(decide.script_replays("== replay of the untouched run\n"), {})

    def test_only_registered_differences_are_allowed(self) -> None:
        history = {"a": "PASS", "f": "PASS", "s": "INCONCLUSIVE", "certificate.1": "PASS", "identity.x": "PASS", "gone": "PASS"}
        now = {"a": "FAIL", "f": "FAIL", "s": "PASS", "certificate.2": "PASS", "new": "PASS"}
        rows = decide.differences(history, now, {"f": {"history": "PASS", "now": "FAIL", "why": "w"}}, {"s": "time"})
        self.assertEqual({row.id: row.allowed for row in rows}, {"a": None, "f": "w", "s": "time", "gone": None, "new": None})
        [row] = decide.differences({"f": "PASS"}, {"f": "PASS"}, {"f": {"history": "PASS", "now": "FAIL", "why": "w"}}, {})
        self.assertIsNone(row.allowed)
        [row] = decide.differences({"s": "INCONCLUSIVE"}, {"s": "FAIL"}, {}, {"s": "time"})
        self.assertIsNone(row.allowed)


class Forgeries(unittest.TestCase):
    def test_each_forgery_changes_one_thing(self) -> None:
        made = {"weakened": forge.weakened(ONE), "unfinished": forge.unfinished(ONE), "axiom": forge.extra_axiom(ONE),
                "reworded": forge.reworded(ONE), "object": forge.other_object(ONE, 9), "claim": forge.other_claim(ONE, TWO),
                "reference": forge.changed_reference(ONE, REFERENCE), "forged": forge.forged_report(ONE),
                "unchecked": forge.unchecked_kernel(ONE)}
        parts = forge.cut(ONE)
        self.assertEqual(parts.text(), ONE)
        for how, text in made.items():
            self.assertNotEqual(text, ONE, how)
            self.assertTrue(text.endswith(parts.tail), how)
            self.assertEqual(text.startswith(parts.head), how != "reference", how)
            self.assertIn("C.c1", text)
            self.assertNotIn("C.c2", text)
        self.assertIn("C.c1 : True := trivial\n", made["weakened"])
        self.assertIn("C.c1 : ¬ (type_of% @even) := by", made["reworded"])
        self.assertIn("(n := (9 : ℕ))", made["object"])
        self.assertIn("C.c1 : (type_of% @odd) → False", made["claim"])
        self.assertIn("theorem even : False := sorry", made["reference"])

    def test_the_frame_forgeries_leave_the_theorem_alone(self) -> None:
        for text in (forge.added_import(ONE), forge.changed_report(ONE)):
            self.assertNotEqual(text, ONE)
            self.assertIn(forge.cut(ONE).lead, text)

    def test_a_forgery_without_its_place_is_refused(self) -> None:
        for attempt in (lambda: forge.other_object(TWO, 9), lambda: forge.other_object(ONE, 7),
                        lambda: forge.other_claim(ONE, ONE), lambda: forge.changed_reference(ONE, "absent : x")):
            self.assertRaises(forge.NotApplicable, attempt)
        self.assertEqual(decide.number_for('[["n", "4:ℕ"]]', [4, 5]), 5)


class Start(unittest.TestCase):
    """F-007: a missing tool is named, the status is 2, and nothing else is reported."""

    def test_each_missing_tool_is_named_and_nothing_runs(self) -> None:
        for hidden in (["bwrap"], ["uv"], ["uv", "bwrap"]):
            with tempfile.TemporaryDirectory() as raw:
                place = Path(raw)
                (place / "bin").mkdir()
                for tool in NEEDED:
                    found = shutil.which(tool)
                    if tool not in hidden and found is not None:
                        (place / "bin" / tool).symlink_to(found)
                bash = shutil.which("bash")
                assert bash is not None
                got = subprocess.run([bash, str(HERE / "accept.sh"), str(place / "ws")], capture_output=True, text=True,
                                     env={"PATH": str(place / "bin"), "HOME": os.environ["HOME"]}, timeout=60, check=False)
                said = got.stdout + got.stderr
                self.assertEqual((got.returncode, (place / "ws").exists()), (2, False), said)
                self._names(hidden, said)

    def _names(self, hidden: Sequence[str], said: str) -> None:
        self.assertEqual(said.count("missing tool"), len(hidden), said)
        for tool in hidden:
            self.assertIn(f"missing tool: {tool} (", said)
        for word in ("[PASS]", "[FAIL]", "[READY]", "=="):
            self.assertNotIn(word, said)


if __name__ == "__main__":
    unittest.main()
