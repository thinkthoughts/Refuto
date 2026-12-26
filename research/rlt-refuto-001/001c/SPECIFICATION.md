# Replay specification and its boundaries

Exported by the release's own command to [witness-spec.json](evidence/run-2/witness-spec.json), SHA-256 `052a912f1ac6e39aaf987e469e12881153e9fc3ffc0085cf2a5b04b227f118bb`. It equals, in 11 fields per witness, the specification that our own code builds from the frozen data.

**Inventory.** 65 Lean witnesses: 60 prove that an instance is false under the edit, and 5 prove again an instance that stays true (`seymour/loops-allowed`, `vp-vnp/gates-valid-through-s`, `vp-vnp/vnp-bits-flipped`, `zeta23/simple-as-at-most-one`, `zeta23/count-without-multiplicity`). 38 name a helper: 31 by qualified name, and 7 in `vp-vnp` through `open`. All 65 need the helper module, because it declares the target instance.

The following was read from `scripts/replay_witnesses.py`. Only the last column was exercised.

| Boundary | What the script checks | Where it stops | Exercised here |
| --- | --- | --- | --- |
| Upstream | the checkout's commit | local changes and the compiled modules in it are trusted | our harness also checked that the checkout is clean |
| Edit | the edited module must compile | | yes |
| Target identity | the proved type is definitionally equal to the instance in the helper module, or to its negation | the helper module is trusted as the meaning of the instance | yes, with wrong type and wrong polarity |
| Edit has an effect | the target instance must fail under the edit | | yes, with an empty edit |
| Kernel acceptance | the theorem is in the kernel environment | the same Lean process compiles the witness and judges it; one kernel | yes |
| Forged output | a random marker per run, and a list of forbidden words | the list is textual | yes, with one forged print |
| Axioms | only `propext`, `Classical.choice`, `Quot.sound` | | yes, with a `sorry` left by a failed tactic |
| Negative tests | the altered witness must fail | **any** failure counts | our harness also checked each reason |
