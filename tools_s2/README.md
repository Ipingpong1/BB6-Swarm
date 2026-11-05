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

```bash
python3 tools_s2/check_ctl.py CERT.json            # or: --jsonl FILE.jsonl
python3 tools_s2/check_wctl.py CERT.json
```

How the checkers were tested:
- `test_checker.py`: differential test against `brute_check.py` (independent explicit enumeration of
  words and explicit cell-level simulation). 5,461 random certificates, 0 disagreements.
- `test_wchecker.py`: whenever `check_wctl` says VALID, brute force finds no violation (302/302);
  597/604 mutated certificates rejected (the 7 accepted mutants were confirmed harmless).
- `sim_member.py`: simulates the real machine on the absolute block grid and checks that every
  macro-boundary configuration is in L (would expose a certificate for a halting machine).

## Search (untrusted)

| file | method |
|---|---|
| `find_ctl_sat.py`, `sweep.py` | SAT (pysat/CaDiCaL) for two DFAs over k-blocks + accepted set ("macro MITM-DFA"). Completeness vs exhaustive enumeration tested (`test_finder_complete.py`). |
| `pds_complete.py`, `sweep_pds.py` | Fixed left DFA → pushdown system → post* (Schwoon) → complete for that DFA (decides whether ANY right side exists), emits a certificate. Left-DFA families: n-gram, n-gram+flag, runs (capped), runs mod p. Tested vs enumeration (`test_pds.py`). Mirror handling via `mirror()` / `unmirror_cert()`. |
| `tnf_search.py`, `tnf_sweep.py` | TNF-style partial DFAs (undefined transitions = dead sink, branch only on needed transitions, halting-tuple pruning, iterative deepening). Makes k = 6..8 searchable. Optional MITM-WFAR-style weights on complete bases. |
| `wctl_lib.py`, `wsweep.py` | Weighted macro CTL: interval fixpoint with widening; n-gram DFAs + single ±1 transition pairs. |
| `cegar.py`, `cegar_sweep.py` | Counterexample-guided left-DFA learning (shortest abstract counterexample → separation pair → smallest consistent DFA by SAT). |
| `shape_dfa.py` | Left DFA from observed tape shapes (trie of RLE tokens from the far-left end). |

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
- `analysis/s2/s8_strong_all.txt`: s8-referee's strong set (824 halters, 1e4 .. 1e13 steps).

Soundness runs (no certificate was ever produced for a halting machine):
- on `sound_all.txt`: SAT (normalised and unnormalised), pushdown n-gram and n-gram+flag, weighted,
  CEGAR;
- on the s8 strong set: SAT (incl. the larger A3 sizes), pushdown n-gram / n-gram+flag / runs mod 2,
  weighted, CEGAR, shape DFAs, TNF; checked with the referee's `soundcheck_strong.py` (0 violations).
Details and numbers: `notes/s2-regular-languages.md`.
