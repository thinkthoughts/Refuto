"""Regression controls for the harness: F-001 classification, F-007 start-up, and the pure decisions.

Run with `python -m unittest` from this directory; the harness runs them before anything else.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from collections.abc import Sequence
from pathlib import Path

import classify

HERE: Path = Path(__file__).resolve().parent
NEEDED: tuple[str, ...] = ("bash", "git", "uv", "bwrap", "sed", "tar", "df", "sha256sum")
CERTIFICATE: str = """import Lean
/- a candidate counts if `#print axioms` says so -/
set_option maxHeartbeats 300000 in
theorem Refuto.Fuzz.Cand.c1 : (type_of% @X.claim) → False := by
  intro h
  first
    | decide

#print axioms Refuto.Fuzz.Cand.c1
"""


class Codex(unittest.TestCase):
    def test_every_recorded_cause_has_its_own_class(self) -> None:
        said = {"ValueError: codex is not installed; codex needs version 0.172.0": "codex-absent",
                "unsupported CLI version 'codex-cli 0.178.0'; expected 0.172.0": "codex-version",
                "the installation must include codex-code-mode-host": "codex-incomplete",
                "TimeoutError: lean did not answer": "unexplained", "": "unexplained"}
        for logs, cause in said.items():
            self.assertEqual(classify.codex_cause(False, logs), cause)
        self.assertEqual(classify.codex_cause(True, ""), "passed")


class Start(unittest.TestCase):
    """F-007: a missing tool is named, the status is 2, and nothing else is reported."""

    def start(self, hidden: Sequence[str]) -> tuple[int, str, bool]:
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
            return got.returncode, got.stdout + got.stderr, (place / "ws").exists()

    def test_each_missing_tool_is_named_and_nothing_runs(self) -> None:
        for hidden in (["bwrap"], ["uv"], ["uv", "bwrap"]):
            status, said, began = self.start(hidden)
            self.assertEqual((status, began), (2, False), said)
            named = [line for line in said.splitlines() if "missing tool" in line]
            self.assertEqual(len(named), len(hidden), said)
            for tool in hidden:
                self.assertIn(f"missing tool: {tool} (", said)
            for word in ("[PASS]", "[FAIL]", "[READY]", "=="):
                self.assertNotIn(word, said)


class Decisions(unittest.TestCase):
    def test_a_search_without_a_finding_is_never_a_pass_for_a_discrepancy(self) -> None:
        def status(id: str, label: str) -> str:
            return classify.edit_status(id, label, ["same"], ["wrong"])
        self.assertEqual([status("wrong", "undetected"), status("wrong", "detected"), status("wrong", "search-incomplete")],
                         ["INCONCLUSIVE", "PASS", "INCONCLUSIVE"])
        self.assertEqual([status("same", "undetected"), status("same", "detected"), status("same", "broken")],
                         ["PASS", "FAIL", "INCONCLUSIVE"])

    def test_only_the_registered_timing_test_may_be_rerun(self) -> None:
        self.assertTrue(classify.suite_verdict([], "t", [], 2))
        self.assertTrue(classify.suite_verdict(["t"], "t", [True, True], 2))
        for failed, reruns in ((["t"], [True, False]), (["t"], [True]), (["t", "u"], [True, True]), (["u"], [True, True])):
            self.assertFalse(classify.suite_verdict(failed, "t", reruns, 2))

    def test_a_tampered_certificate_stays_well_formed(self) -> None:
        for how, has in (("weakened", ": True := trivial"), ("sorry", "→ False := by\n  sorry\n"),
                         ("extra-axiom", "axiom rltCheat : False\n\nset_option")):
            text = classify.tampered(CERTIFICATE, how)  # type: ignore[arg-type]
            self.assertIn(has, text)
            self.assertEqual(text.count("theorem Refuto.Fuzz.Cand.c1"), 1)
            self.assertTrue(text.startswith("import Lean\n/- a candidate"))
            self.assertTrue(text.endswith("\n#print axioms Refuto.Fuzz.Cand.c1\n"))

    def test_statements_and_moved_constants(self) -> None:
        before = classify.statement("noise\nrlt.statement\tT\nrlt.constant\ta\t1\nrlt.constant\tb\t2\n")
        assert before is not None
        self.assertEqual(before, ("T", {"a": "1", "b": "2"}))
        self.assertEqual(classify.moved(before[1], {"a": "1", "b": "3", "c": "4"}), ["b", "c"])
        self.assertIsNone(classify.statement("error: unknown constant"))


if __name__ == "__main__":
    unittest.main()
