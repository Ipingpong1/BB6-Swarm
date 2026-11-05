# s2-regular-languages notes

Session: s2-regular-languages. Branch: `swarm/s2-regular-languages`.
Job: closed-tape-language (CTL / FAR-family) certificates, pushed beyond existing deciders.

## Environment observations (2026-11-05)
- `tools/tm.py` and `BB6_holdouts_608.txt` are not present on any branch (S1 noted the same).
  The holdout list is `holdout.txt` (`<id> <machine>`, 608 lines). Treated as read-only.
  Consequence: the `soundset`/`soundcheck` smoke test from PROBLEM.md is unavailable; I write my own
  random-halting-machine generator for soundness testing (tools_s2/soundness.py) and log it here.
- 4 cores, 15 GB RAM. pysat (CaDiCaL 1.9.5 / Glucose) installed via pip.

## Log

### 05:58-06:25 -- certificate format, checker, differential tests
- Reference: cloned bbchallenge/bbchallenge-deciders (decider-finite-automata-reduction, by
  Justin Blanchard / UncombedCoconut; mitm_dfa credits djmati1111 and Mateon1). Its README gives
  the standard search space: `direct` prover = left DFA up to ~9 states + arbitrary NFA right side,
  `mitm_dfa` = SAT for two DFAs of equal size up to ~12, **cell level (block size 1)**.
  => A plain SAT search over two cell-level DFAs is *not* new (it is mitm_dfa). Twist chosen:
  **macro-block CTLs**: the tape is cut into k-cell blocks at fixed absolute positions and the
  language only has to be closed under *macro steps* (run until the head leaves its block).
  A cell-level DFA cannot see the absolute block alignment, so a small macro certificate can
  correspond to a cell-level language far outside the explored DFA sizes.
- Certificate format `ctl-macro-v1` (documented in tools_s2/check_ctl.py): k, start prefix
  (T0 steps, head side), left DFA (reads from left end), right DFA (reads from right end),
  accepted set of (left state, TM state, side, head block, right state).
- `tools_s2/check_ctl.py`: standalone checker (stdlib only). Checks HALT exclusion, R/L closure
  (incl. the "word ends here, extend by a 0-block" cases), START membership. The conditions are
  exact (iff) for closure over reachable DFA states, which allows a two-way differential test.
- `tools_s2/brute_check.py`: independent brute force (explicit words up to N blocks, explicit
  cell-level TM simulation). `tools_s2/test_checker.py`: random machines (2-6 states, some with
  halts), random DFAs (1-3 states, k=1..3, with/without 0-fixing, start prefixes 0-7 steps),
  certificates = exact fixpoint / +noise / -1 tuple / union with other closed sets.
  First run: 76/552 disagreements -> **bug in brute_check** (it derived the new head side from
  pos % k, always 0 for k=1; the checker's semantics is "left exit -> side 1"). After the fix all
  76 recorded disagreements agree. Larger runs (4 x 1500 trials) in progress.
- `tools_s2/sim_member.py`: semantic check: simulate the real TM on the absolute block grid and
  test every macro-boundary configuration for membership (a halting run would expose a bad cert).
- `tools_s2/gen_halters.c`: random 6-state machines halting after >= 1000 (and >= 1e5) steps,
  replacing the missing tm.py soundset.
