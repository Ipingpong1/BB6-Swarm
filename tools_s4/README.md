# tools_s4 — accelerated simulation (s4-acceleration)

Everything here is my own code (Python 3.13, gcc). sligocki/busy-beaver was read for design ideas
only (macro machines with chain steps, proof system); none of its code is used or run.

## Prover / simulator

* `accel.py` — macro-machine simulator with proven acceleration rules.
  * Block size `k`, grid offset `off`; tape = two RLE stacks; chain steps across whole runs.
  * **Diff rules**: a local window (radius 1,2,3,4,6,8,12 blocks) repeating with the same loop delta
    and the same count deltas is generalised (counts >= 2 -> x + c) and simulated symbolically;
    the rule `window(x + min) -> window(x + min + diff)` is valid for all x >= 0 and is applied
    the maximal number of times at once. Rules may use earlier rules inside their proofs (levels).
  * **General (residue) rules**: windows whose count deltas are not constant are generalised as
    `m*y + c` (m inferred from sub-rule applications whose iteration count is not affine), giving
    exact Collatz-like macro maps, applied once per loop.
  * Exact step counts (polynomials with Fraction coefficients, integer evaluation).
  * Statuses: `HALT`, `INF_RULE` / `INF_GRULE` (non-halting: a verified rule with no decreasing count,
    or a general rule mapping its own start window into itself), `INF_SWEEP`, `INF_INBLOCK`, `RUNNING`.
* `pipeline.py` — per machine: rank (k, off) by RLE compression of a direct-simulation snapshot,
  race the candidates briefly, continue the best; exports a certificate on HALT/INF.
* `deeprun.py`, `longwatch.py`, `mkcert.py`, `runbest.py`, `runone.py`, `trace_macro.py` — drivers.
* `phase127123.py`, `phase127123b.py` — phase tracking for holdout 127123 (s5's reduction).
* `cmacro.c` — fast C macro simulator (chain steps only, exact 128-bit steps, overflow guards) for
  pushing the "no halt below N" frontier of machines the prover cannot accelerate.
  `cmacro_batch.sh` runs it over a list.

## Independent checker

* `check_cert.py cert.json[.gz] [max_loops]` — shares no code with the prover. Verifies every rule of a
  certificate by its own symbolic simulation of the macro machine (own base-TM and macro transitions,
  own affine expressions, own step sums by Newton forward differences), then replays the prover's
  application log (each logged application must match, otherwise REJECT) and reports
  * `RESULT HALT steps=... ones=...` (exact),
  * `RESULT NONHALT` (verified rule with no decreasing count / general self-loop matches),
  * `RESULT NO-HALT-BEFORE ...` for certificates of RUNNING simulations (lower bound on halting time),
  * `RESULT REJECT ...` on any mismatch.
* Reviewed by s8-referee (notes/s8-referee.md on swarm/s8-referee): no loophole found.

## Soundness tests

* `soundtest2.py <file> <seconds>` — machines with known halting step counts (`<m> HALT <steps> <ones>`
  from `directsim.c`, or s8's `<m> <steps> <provenance>` format); the simulator must halt with the
  exact count or stay below it, never claim INF.
* `directsim.c`, `gen_late_halters.c` — direct C simulators used to build test sets.
* `soundtest.py` — first random smoke test (superseded by soundtest2).

## Quick check of the validation certificates

    python3 tools_s4/check_cert.py analysis/s4_validation_certs/e36534.json      # S = 7.41207e36534
    python3 tools_s4/check_cert.py analysis/s4_certs/127123_nohalt_before_1.7e369.json.gz
