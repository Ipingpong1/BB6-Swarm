# tools_s3 — s3-counters toolchain

## Trusted component
- `ccheck.py` — **certificate checker** (self-contained, imports nothing else from this directory).
  `python3 ccheck.py cert.json` prints `CERTIFICATE VALID: <machine> does not halt` or the first error.
  Certificates: rules (symbolic configurations with affine exponents, proved by TM steps, verified shift-chains,
  earlier rules, induction with the induction variable fixed in the IH, case splits `mod` / `lt` / `ge`), a finite
  set of full-tape *shapes* (each must reach an instance of a shape after >= 1 TM step on every branch), and a
  start proof from the blank tape. Format documented in the module docstring.
  Tests: `python3 tests/test_ccheck.py` (includes halting machine, wrong goals, zero-step loop, bad IH, bad
  `ge` splits — all rejected — and sligocki's double-induction counter rule — accepted).

## Prover side (untrusted; produces certificates)
- `autoprove.py` — symbolic simulation with chain steps, loop acceleration (one-iteration rule + n-fold
  induction rule), residue / threshold / comparison ("race") splits, regrouping of literal runs, closing
  branches by unification with a shape list.
- `autoshape.py` — guesses shapes from empirical edge events (lower bounds, residues, pairwise affine
  relations) and runs the prover.
- `prove.py` (one machine, explicit shapes), `batch.py` (list of machines; each certificate is re-verified by a
  separate `ccheck.py` process).
- `concrete_validate.py` — independent sanity check of a certificate by direct simulation (rules on random
  instances, shape instances simulated until they meet a shape).

## Simulators / exploration
- `tmsim.c` (direct C simulator with snapshot events), `rle.py`, `macro.py`, `events.py`, `accel.py`
- `fastsim.py` (exact run-length simulator with arbitrary-word blocks and chain steps; canonical forms)
- `track.py` (print canonical tapes at edge events matching a regex), `regimes.py`
- `screen.py` (fixed-shape screen), `recur.py` / `recur_batch.py` (phase graph + affine fits)
- `sweep.py` / `sweep_batch.py` (parameter sweeps of shapes; weak triage)
- `fammap.py`, `onepar.py`, `onepar_batch.py` (**one-parameter macro maps by exact simulation** — the tool
  that exposed the overflow-type recurrences of 101957 / 31371)
- `cfammap.c` (**fast generic one-parameter family map** in C: `cfammap <machine> "<key with one @>" N0 N1 maxsteps`)
- `census.py` + `census_report.py` (family census over all holdouts -> `analysis/s3-census.md`), `recheck_nohalt.py`,
  `shallow.py` (depth of the residue-class structure of a family map)
- `overflow_fit.py`, `ofit_c.py` (detect overflow-type maps: halting set {2^k - c}, fits per 2-adic class)
- `prove_rule.py` (prove one macro rule LHS -> RHS with the prover, verify rules-only with ccheck)
- `m101957.c`, `m31371.c`, `m17454.c`, `m17454lvl.c` (machine-specific macro-map / level programs)
- `halt_search.py` (accelerated halting search; weak, see notes)
- `gen_dev.py` (random development / soundness sets)

## Validation summary (see notes/s3-counters.md)
- dev set of 60 random sublinear-growth machines: 46 valid certificates (first prover version), 50 valid with the final prover; all pass `concrete_validate.py`;
- 31 long-running halting champions (sligocki Machines/): 0 certificates (first and final prover versions).
