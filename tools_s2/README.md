# tools_s2 — closed-tape-language (FAR family) certificates, session s2-regular-languages

Everything here is about **closed tape languages (CTLs)**: a set L of tape configurations that
contains the start configuration, is closed under the machine's step relation, and contains no halting
configuration. If such an L exists, the machine never halts. Search code is untrusted; only the
checkers below decide validity.

## Checkers (trusted part — standard library only, audit these)

| file | certificate format | what it checks |
|---|---|---|
| `check_ctl.py` | `ctl-macro-v1` | k-cell macro blocks at fixed absolute positions, left DFA (reads from the left end), right DFA (reads from the right end), accepted set of (left state, TM state, head side, head block, right state). Checks HALT exclusion, closure under macro steps (including the "word ends, extend by a 0-block" cases), START membership after an optional simulated prefix of T0 steps. Conditions are exact (iff) over reachable DFA states. The full semantics and soundness argument are in the docstring. |
| `check_wctl.py` | `wctl-macro-v1` | Same, plus integer weights on DFA transitions and a weight-sum interval per accepted tuple (macro-block generalisation of MITM-WFAR). Uses exact per-state weight ranges (Bellman-Ford, ±inf on cycles); conditions are sufficient. |
| `check_lb.py` | `ctl-lb-v1` | **Impossibility** certificates, never a decision: "no closed language containing the configuration at step T0 whose left (right) automaton, DFA or NFA, has <= N states" (k = 1; with fields `k`, `grid`: no ctl-macro-v1 certificate with that block grid and a <= N-state DFA on that side). Re-simulates T0 steps, checks the run w^e on the tape (strictly on the claimed side, inside every representing word), N <= e (or the number of complete lcm(|w|,k)-periods), a witness for every d <= N, and that every witness configuration (run pumped to e+t*d or e-d copies) halts after exactly the claimed number of steps. The pumping-lemma argument is in the docstring. |
| `check_fool.py` | `ctl-fool-v1`, `ctl-fool-v2`, `ctl-fool-v3` | **Impossibility** certificates (fooling sets), never a decision: "no closed language containing the configuration at step min(times) whose left (right) automaton, DFA or NFA, has <= N states" (k = 1; scanned cell part of the rest). v1: n reachable configurations, every pair has a halting CROSSING (side part of one + rest of the other); v2: vertices are CUTS (configuration, j cells left of the head) and the splices are prefix(a) + rest(b), which includes removals and t-fold duplications within one configuration (so v2 subsumes the pumping bounds of ctl-lb-v1). Re-simulates every configuration, rebuilds every splice, checks that it halts after exactly the claimed steps and that every pair is covered. v3: block version (k, grid; vertices at block crossings, cuts in blocks) = statements about ctl-macro-v1 with block size k and that grid; a bound for all grids needs one certificate per grid. Argument in the docstring. |

```bash
python3 tools_s2/check_ctl.py CERT.json            # or: --jsonl FILE.jsonl
python3 tools_s2/check_wctl.py CERT.json
python3 tools_s2/check_lb.py --jsonl analysis/s2/lb/lb_fragile_1e6.jsonl
python3 tools_s2/lb_summary.py /tmp/t.md analysis/s2/lb_table.jsonl   # re-checks the best bound per machine-side (check_lb / check_fool)
```

How the checkers were tested:
- `test_checker.py`: differential test against `brute_check.py` (independent explicit enumeration of
  words and explicit cell-level simulation). 5,461 random certificates, 0 disagreements.
- `test_wchecker.py`: whenever `check_wctl` says VALID, brute force finds no violation (302/302);
  597/604 mutated certificates rejected (the 7 accepted mutants were confirmed harmless).
- `sim_member.py`: simulates the real machine on the absolute block grid and checks that every
  macro-boundary configuration is in L (would expose a certificate for a halting machine).
- `test_check_lb.py`: mutation test for check_lb (1909/1919, 1437/1442 and 536/540 mutants rejected;
  every accepted mutant inspected and genuinely valid). `test_pump_membership.py`: the pumping argument
  checked against valid ctl-macro-v1 certificates (pumped configurations predicted to be in L must stay
  in L and never halt). `test_lb_consistency.py`: bounds vs certificates on the same machines (so far
  vacuous: random certifiable machines have no halting pumps).
- `test_check_fool.py`: mutation test for check_fool (v1 and v2); every accepted mutant re-verified
  with an independent list-based simulator (all genuinely valid: e.g. a duplication far from the
  halting region halts at the same step). `test_fool_consistency.py`: fooling bounds vs SAT
  certificates on the same random machines (non-vacuous: bound = certificate size - 1 occurs).
  `test_fool_independent.py`: differential test of check_fool (v2/v3) against an independent
  re-implementation on certificates and all their mutants (0 disagreements on 3,900 mutants).
  `test_fool_vs_certs.py`: fooling bounds vs the known valid positive-control certificates.

## Search (untrusted)

| file | method |
|---|---|
| `find_ctl_sat.py`, `sweep.py` | SAT (pysat/CaDiCaL) for two DFAs over k-blocks + accepted set ("macro MITM-DFA"). Completeness vs exhaustive enumeration tested (`test_finder_complete.py`). |
| `pds_complete.py`, `sweep_pds.py` | Fixed left DFA → pushdown system → post* (Schwoon) → complete for that DFA (decides whether ANY right side exists), emits a certificate. Left-DFA families: n-gram, n-gram+flag, runs (capped), runs mod p. Tested vs enumeration (`test_pds.py`). Mirror handling via `mirror()` / `unmirror_cert()`. |
| `tnf_search.py`, `tnf_sweep.py` | TNF-style partial DFAs (undefined transitions = dead sink, branch only on needed transitions, halting-tuple pruning, iterative deepening). Makes k = 6..8 searchable. Optional MITM-WFAR-style weights on complete bases. |
| `wctl_lib.py`, `wsweep.py` | Weighted macro CTL: interval fixpoint with widening; n-gram DFAs + single ±1 transition pairs. |
| `cegar.py`, `cegar_sweep.py` | Counterexample-guided left-DFA learning (shortest abstract counterexample → separation pair → smallest consistent DFA by SAT). |
| `shape_dfa.py`, `shape2_dfa.py`, `shape_sweep.py` | Left DFA from observed tape shapes (trie of RLE tokens from the far-left end; shape2: periods <= 10 and repeated token groups), completed by `pds_complete`. `shape_sweep.py [--nested]` runs it over a list. |
| `lbpump.c`, `lbpumpk.c`, `lb_export.py` | Search for `ctl-lb-v1` lower bounds (cell level / block size k); export to JSON for `check_lb.py`. |
| `fool.c`, `foolcut.c`, `foolext.c`, `foolextk.c`, `fool_export.py`, `lb_summary.py` | Search for fooling-set bounds: sample reachable configurations, compute all crossings (fool.c) or all splices of cuts (foolcut.c), exact maximum clique (branch and bound with colouring bound, node limit) of the "some splice halts" graph; foolext: exact clique of crossings, then its common neighbourhood among all cuts (optionally relaxed), then exact clique; foolextk: block version (all grids). Export to `ctl-fool-v1` / `v2` / `v3`; `lb_summary.py` re-checks all bound certificates and tabulates the best per machine-side. |

## Diagnostics (no claims)

- `abs_cex.py`, `prestar.py`: shortest abstract counterexample for a given left DFA and the first
  point where it deviates from the real run ("the lie"); pre* of halting heads; doomed-restricted BFS.
- `pump.c`: **pumping-robustness test**. Pump one run w^e of a reachable configuration to w^(e±p)
  (or set e to 1..13) and simulate. A halting pumped configuration rigorously rules out every closed
  language containing it, and by the pumping lemma rules out regular languages that do not count that
  run exactly. Self-test: p = 0 must reproduce the real continuation.
  `gcc -O2 -o pump tools_s2/pump.c && ./pump holdout.txt 1000000 1000000 [a]`
- `rle_trace.py`: run-length compressed tape at record events.

## Soundness test material

- `gen_holdout_halters.py`: for every holdout M and transition τ that M uses (first use at step t),
  M[τ := halt] halts at exactly step t. 6,078 machines, independently re-verified.
- `gen_halters.c`: random 6-state halters (first-use trick).
- `analysis/s2/sound_all.txt`: 6,089 entries / 6,010 distinct halting machines (the above + BB(2..6)
  champions).
- `analysis/s2/s8_strong_all.txt`: s8-referee's strong set as of 07:30 (824 halters, 1e4 .. 1e13
  steps); `s8_strong_extra99.txt`: the 99 halters added since (923 in total, `s8_strong_all923.txt`),
  run through every search by `analysis/s2/s8x_soundness.sh`.

Soundness runs (no certificate was ever produced for a halting machine):
- on `sound_all.txt`: SAT (normalised and unnormalised), pushdown n-gram and n-gram+flag, weighted,
  CEGAR;
- on the s8 strong set: SAT (incl. the larger A3 sizes), pushdown n-gram / n-gram+flag / runs mod 2,
  weighted, CEGAR, shape DFAs, TNF; checked with the referee's `soundcheck_strong.py` (0 violations).
Details and numbers: `notes/s2-regular-languages.md`.
