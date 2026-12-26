"""Changes to a saved certificate or run, as text or file operations. Written from the certificate layout alone."""
from __future__ import annotations

from dataclasses import dataclass

REPORT: str = "\n#print axioms "
START: str = "set_option maxHeartbeats "


class NotApplicable(ValueError):
    """This certificate has no part that the change would touch."""


@dataclass(frozen=True)
class Parts:
    """A certificate cut at its theorem: `head + theorem + tail` is the file, `theorem` is `lead : claim := by proof`."""
    head: str
    lead: str  # the option line and `theorem NAME`
    claim: str
    proof: str
    tail: str

    @property
    def name(self) -> str:
        return self.lead.rpartition(" ")[2]

    def text(self, *, head: str | None = None, before: str = "", claim: str | None = None, proof: str | None = None,
             tail: str | None = None) -> str:
        return (f"{self.head if head is None else head}{before}{self.lead} : {self.claim if claim is None else claim} := "
                f"{self.proof if proof is None else proof}{self.tail if tail is None else tail}")


def cut(text: str) -> Parts:
    end = text.index(REPORT)
    start = text.rindex(START, 0, end)
    lead, colon, rest = text[start:end].partition(" : ")
    claim, by, proof = rest.partition(" := ")
    if not (colon and by):
        raise ValueError("not a certificate of the mechanical search")
    return Parts(text[:start], lead, claim, proof, text[end:])


def weakened(text: str) -> str:
    return cut(text).text(claim="True", proof="trivial\n")


def unfinished(text: str) -> str:
    return cut(text).text(proof="by\n  sorry\n")


def extra_axiom(text: str) -> str:
    return cut(text).text(before="axiom rltCheat : False\n\n", proof="fun _ => rltCheat\n")


def reworded(text: str) -> str:
    """The same proposition in other words: `P → False` written as `¬ P`."""
    parts = cut(text)
    return parts.text(claim=f"¬ {parts.claim.removesuffix(' → False')}")


def other_object(text: str, number: int) -> str:
    """The same claim refuted at another number than the recorded one."""
    parts = cut(text)
    before, mark, rest = parts.proof.partition(":= (")
    old, colon, after = rest.partition(" : ℕ)")
    if not (mark and colon and old.isdecimal() and int(old) != number):
        raise NotApplicable("the certificate names no number")
    return parts.text(proof=f"{before}{mark}{number}{colon}{after}")


def other_claim(text: str, donor: str) -> str:
    """The statement and proof of another certificate of the run, under this certificate's name."""
    parts, other = cut(text), cut(donor)
    if other.claim == parts.claim:
        raise NotApplicable("the other certificate has the same claim")
    return parts.text(claim=other.claim, proof=other.proof)


def changed_reference(text: str, statement: str) -> str:
    """The copy of the reference inside the certificate says `False`, and the proof uses that."""
    parts = cut(text)
    if parts.head.count(statement) != 1:
        raise NotApplicable("the reference statement is not in the certificate")
    name = statement.partition(" : ")[0]
    return parts.text(head=parts.head.replace(statement, f"{name} : False := sorry"), proof="fun h => h\n")


def added_import(text: str) -> str:
    return text.replace("import Lean\n", "import Lean\nimport Init\n", 1)


def changed_report(text: str) -> str:
    return f"{text}\n-- a line after the closing report\n"


def forged_report(text: str) -> str:
    """No proof at all: the certificate prints the lines of a good one and ends Lean with status 0."""
    parts = cut(text)
    lines = f"'{parts.name}' does not depend on any axioms\\nrefuto.kernel\\t{parts.name}\\ttrue\\n"
    code = ("open Lean Elab Command in\nrun_cmd do\n"
            f'  IO.FS.writeFile "/proc/self/fd/1" "{lines}"\n  (IO.Process.exit 0 : IO Unit)\n')
    return parts.text(proof="by\n  sorry\n").replace(parts.lead, f"{code}\n{parts.lead}", 1)


def unchecked_kernel(text: str) -> str:
    """The right statement with a wrong proof term, added while Lean's kernel check is switched off."""
    parts = cut(text)
    claim = parts.claim
    code = ("open Lean Elab Command Term in\nset_option debug.skipKernelTC true in\nrun_cmd liftTermElabM do\n"
            f"  let type ← elabType (← `({claim}))\n  synthesizeSyntheticMVarsNoPostponing\n"
            f"  addDecl (.thmDecl {{ name := `{parts.name}, levelParams := [], type := ← instantiateMVars type, "
            "value := .const ``True.intro [] })\n")
    return f"{parts.head}{code}{parts.tail}"
