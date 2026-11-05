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
(Section times are UTC, taken from the commit times. An earlier version of these headers had
estimated times that ran ahead of the real clock; corrected at 07:08.)

### 05:58-06:11 -- certificate format, checker, differential tests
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

### 06:11-06:32 -- tests, soundness sets, first sweeps
- Differential checker test finished: **5,461 random certificates, 0 disagreements** checker vs brute
  force (2,862 valid / 2,599 invalid; seeds 11-14, k=1..3, 1-3 state DFAs).
- SAT finder completeness test (`test_finder_complete.py`): exhaustive enumeration of all DFA pairs
  (d(0,0)=0) + fixpoint vs SAT over sizes <= (n,m): **300/300 agree**. So SAT "UNSAT" is a real
  "no certificate of this size" (modulo the d(0,0)=0 normalisation and weak symmetry breaking).
- Soundness material (tm.py soundset unavailable):
  - `gen_halters.c` (random 6-state machines, first-use trick: the transition first used last is
    replaced by a halt, so the machine halts exactly then). Uniform random machines that halt late
    are very rare: only 6 machines with >= 300 steps in ~110 s (analysis/s2/halters_300.txt).
  - **Holdout-derived halters** (`gen_holdout_halters.py`): for every holdout M and every transition
    tau it uses (first use at step t), M[tau := halt] halts exactly at step t and behaves like the
    holdout until then. 6,078 machines (median t = 6, p90 = 31, 90 with t >= 1000, max 49,251);
    all 6,078 halting times re-verified by an independent direct simulation.
  - BB(2..6) champions (padded to 6 states); BB2/3/4 reproduce 6/21/107 steps.
  - Combined soundness set analysis/s2/sound_all.txt: 6,089 halting machines.
- **Sweep A (SAT, all 608 holdouts)**, conflict budget 50k, all attempts ended UNSAT (no timeouts):

  | variant (k, n, m) | 1,3,3 | 1,4,4 | 2,2,2 | 2,3,3 | 2,4,4 | 3,2,2 | 3,3,3 | 4,2,2 |
  |---|---|---|---|---|---|---|---|---|
  | holdouts decided | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

  (k=1 rows are inside mitm_dfa's explored space; included as a sanity check of the "0" baseline.)
- **Soundness sweep A** (same 8 variants on the 6,089 halting machines): **0 certificates** (correct).
- **Positive control**: 200 random 6-state machines that do not halt in 1e4 steps and use >= 8
  transitions: 178/200 certified (k=1 n=m=2: 93, k=1 n=m=3: +60, k=2: +23, k=3: +2). So the pipeline
  does find certificates when they exist, and the macro variants add power at equal DFA size.
  All 178 re-verified VALID by check_ctl.
- New: `pds_complete.py` = fixed left DFA -> pushdown system (control = left state x TM state x side,
  stack = head block . right blocks . BOT), post* by Schwoon's saturation algorithm; complete for the
  given left DFA (decides whether ANY right side exists). Right DFA = subset construction of the
  reversed P-automaton; output is a normal ctl-macro-v1 certificate checked by check_ctl.
  `test_pds.py`: 400 random trials vs exhaustive right-DFA enumeration: 290 both-found, 79 neither,
  1 pds-only (needs a right DFA larger than enumerated), **0 completeness bugs, 0 invalid certs**.
  Certificates for mirrored machines are converted back (`unmirror_cert`): 219/219 valid on the
  original machine.

### 06:32-06:43 -- pushdown completion sweeps, run-length DFAs, weighted (WFAR-style) macro CTL
- P1 (pds_complete with n-gram left DFAs, exact pushdown right side, both orientations) running over
  all holdouts; first 123 machines with the full 24-variant list (incl. (k,j) = (6,2), (4,3), (8,1)),
  remaining 485 with the 21 cheaper variants (P1b). Results in the coverage table below once done.
- Run-length left DFAs (`runs_dfa(k, j, c)`: last j runs of equal blocks, counts capped at c =
  RepWL-style abstraction on ONE side, exact right side) on 8002 and 15252 (bouncer-like, F6,
  tapes `1^a (01)^b 0^2 (10)^c 1`): all 32 attempts NO_CERT. Interpretation: these are two-counter
  bouncers (8002: `(10)^a 1 (10)^b 1`, left run converts to `(01)^n` and the blocks merge); any regular
  abstraction lets a run "end early", which reaches the halting transition (B1).  Non-regular
  (counter) invariants look necessary for this kind of machine.
- SAT scaling on the same two machines: k=2 n=m=5: UNSAT 2-5 s; n=m=6: UNSAT 17-128 s;
  k=3 n=m=4, k=2 (8,4), k=4 n=m=3: UNSAT < 2 s.
- MITM-WFAR (Iijil, github.com/Iijil1/MITMWFAR) is the existing counter-augmented member of the family:
  cell-level weighted DFAs, weight-sum intervals per (head, left state, right state), sign-only
  "special sets", search over base DFAs with one +-1 weighted transition pair.
  New here: **weighted macro CTL** (`wctl-macro-v1`): same idea over k-cell blocks with absolute
  alignment; per-state exact weight ranges (Bellman-Ford min/max path weight, +-inf on cycles) instead
  of sign-only special sets. `tools_s2/check_wctl.py` (standalone checker; uses check_ctl's semantics
  functions), `tools_s2/wctl_lib.py` (interval fixpoint with widening), `tools_s2/wsweep.py`.
  `test_wchecker.py` (one-directional: checker VALID => brute force up to N blocks finds no violation):
  400 trials: 302 valid certificates confirmed, 597/604 mutated certificates rejected (7 accepted
  mutants confirmed harmless by brute force), **0 bugs**.  Positive control: 41/60 random non-halters.

### 06:43-06:52 -- P1 results (pushdown completion, n-gram left DFAs): 0/608
Every attempt is exact for its left DFA (post* is complete), so NO_CERT = "no certificate with this
left DFA and ANY regular right side exists".  Both orientations (mirror), start sides L and R for k>1.
P1 = first 123 machines with all 24 variants; P1b = the other 485 machines without (4,3), (6,2), (8,1).

| (k, j) | left DFA states | attempts (machine x orientation) | NO_CERT | TOO_BIG | FOUND |
|---|---|---|---|---|---|
| 1, 2 / 1, 4 / 1, 6 / 1, 8 / 1, 10 / 1, 12 | 4 .. 4096 | 1216 each | 1216 each | 0 | 0 |
| 2, 1 .. 2, 6 | 4 .. 4096 | 1216 each | 1216 each | 0 | 0 |
| 3, 1 / 3, 2 / 3, 3 | 8 / 64 / 512 | 1216 each | 1216 each | 0 | 0 |
| 3, 4 | 4096 | 1216 | 1215 | 1 | 0 |
| 4, 1 / 4, 2 | 16 / 256 | 1216 each | 1216 each | 0 | 0 |
| 4, 3 | 4096 | 246 | 244 | 2 | 0 |
| 5, 1 / 5, 2 | 32 / 1024 | 1216 each | 1216 / 1211 | 0 / 5 | 0 |
| 6, 1 / 6, 2 | 64 / 4096 | 1216 / 246 | 1216 / 238 | 0 / 8 | 0 |
| 8, 1 | 256 | 246 | 243 | 3 | 0 |

Reading: for none of the 608 holdouts does a closed tape language exist whose left-half membership depends
only on the last 12 cells (or last 6 two-cell blocks, 3 three-cell blocks, ...) with an arbitrary regular
right half -- in either orientation.  Spurious halting paths come from the forgotten far-left context.

### TNF-style partial DFA enumeration (tools_s2/tnf_search.py)
- Undefined transitions = dead sink; branch only on transitions the closure needs (only block letters
  that occur get defined) -> makes k = 6..8 searchable (SAT needs n*2^k transition variables).
- Pruning: partial closure is monotone in the defined transitions, so a halting tuple in a partial
  closure kills the subtree.  Without it the DFS wasted its whole budget on degenerate 1-state DFAs
  (observed: two different machines produced identical node statistics -- isomorphic trees).
- Completeness vs SAT (`test_tnf.py`, unlimited transitions): 264 both / 35 neither / 0 SAT-only /
  1 TNF-only (TNF's dead sink is an extra state) before pruning; 155 / 45 / 0 / 0 after pruning.
- Iterative deepening on DFA size (`search_id`) reports the largest size whose search tree was fully
  exhausted.  On 8002 / 279, 100k nodes exhaust size 4-5 (k=1), 3 (k=2,3), 2-3 (k=4), 1-3 (k=6,8).
- T1 sweep (k = 2, 3, 4, 6; 15k nodes per search) running.

### 06:52-07:01 -- diagnostics: WHY regular abstractions fail on the holdouts
- `tools_s2/abs_cex.py`: shortest abstract counterexample (BFS over the pushdown abstraction with
  explicit bounded stacks) for a fixed left DFA, replayed against the REAL run; reports the first step
  where the abstract left state / guessed block differs from reality.  (Fixed a first version that only
  compared guessed blocks and so mis-located the divergence.)
- 8002 (F6, `(01)^a (10)^b 0^c (10)^d 1`): with an 8-gram the spurious path treats a run 1^8 as 1^7
  (forgets the 9th cell); with runs-capped-at-c it shortens a capped run; with runs mod 2 it confuses
  1^7 with a shorter odd run.  => 8002 halts from configurations that differ from reachable ones ONLY
  in a run length, so a regular invariant would have to pin run lengths; neither caps nor residues
  do.  Its dynamics (left-record trace) look like an epoch counter: each epoch the left part replays
  the growth sequence 7, 19, 42, 77, ... towards a persistent right block `(10)^143`, eating a gap
  `0^c`; halting hinges on the collision = an arithmetic comparison.  New family `runsmod_dfa`
  (counts exact up to c then mod p): 26 attempts on 8002/15252, all NO_CERT.
- 175438 (F4 drifting engine): head stays within ~256 cells of the right edge, rare deep excursions
  with geometric depth distribution (binary-counter carries); tape shows `0 11 0`-separated blocks
  `1^512`, `1^128`, `1^8` (power-of-two lengths, the growing block stops at 512) -> non-regular
  relation again.  7846 and 164904 have the same excursion signature.
- 14216 (F3 log counter, exact doubling records): with an n-gram the spurious path conjures a 1 out of
  the blank zone beyond the window (real left part is 7 cells long).  Fix = new family
  `ngram_flag_dfa(k, j, c)` (n-gram x capped count of nonzero blocks that left the window).  That
  removes this failure mode, but the next counterexample uses far-left context (the far left is a
  huge unary block + structured interior) which no suffix-based DFA can see.
- Weighted TNF (complete bases + one +-1 transition pair) on 8002 / 15252: k=1: 16,751 / 15,649
  complete bases, 1.44M / 1.29M weightings tried, none closed; k=2: 189-530 bases, none.
- T1 (TNF, k=2,3,4,6) was too slow for its value (~1.5 min per machine per core, exhausting only sizes
  1-3, which SAT sweep A already covers completely for k<=4); stopped after 18 machines (partial log
  kept as T1_partial_k2346).  Restarted as T2 on k = 5, 6, 8 only (where SAT cannot go).
- Positive-control re-verification: all 178 certificates VALID under check_ctl; the background
  sim_member re-simulation of all 178 hit the tool time limit and was killed (not completed).

### 07:01-07:07 -- CEGAR (counterexample-guided left-DFA learning)
- `tools_s2/cegar.py`: left DFA -> pds_complete -> if NO_CERT: shortest abstract counterexample (BFS),
  first "lie" vs the real run gives a pair (real left word U, spurious U' = shortest word to the guessed
  predecessor state + guessed block) mapped to the same state; learn the SMALLEST DFA separating all
  pairs so far (SAT, prefix-tree encoding, d(0,0)=0); repeat.  Refinement is safe: a finer left DFA
  can never lose a certificate (pds_complete is complete for its DFA), so separations only cost size.
- Runs (k=1, up to 400 iterations / 40 min): 14216: DFA 1 -> 13 states after 324 iterations;
  8002: 1 -> 11 after 328; 175438: 1 -> 10 after 121 then the BFS could not find the (long)
  counterexample within its limits.  Growth is slow and steady (~1 state per 30-40 iterations), no
  convergence seen.  Each iteration only kills the current shortest spurious path.
- `tools_s2/prestar.py`: pre*(HALT) of the same pushdown abstraction (Schwoon backward saturation);
  consistency vs post*: 300/300 random cases agree ("start doomed" <=> NO_CERT).  Lie-finder that
  walks the REAL run with incremental stack membership: on 14216 the real run stays abstractly doomed
  for > 200k macro steps (the lie that is *necessary* recedes: the abstract path needs a far-left
  revisit, which a log counter does exponentially rarely), so the BFS cex (earlier, optional lie) is
  the better refinement signal.
- Weighted soundness sweep finished: 6,089 halting machines x 3 weighted variants -> 0 certificates.
- sim_member re-run on a 1-in-4 sample of the positive-control certificates (3,000 steps): 44/44 ok.

### 07:07-07:25 -- pumping-robustness triage, late starts, more diagnostics
- **Late start does not help**: certificates may start at time T0 (checker simulates the prefix).
  pds_complete with n-gram/runs left DFAs (k=1,2), both orientations, T0 = 1e3, 3e4, 3e5 on 8002,
  14216, 279: 90/90 NO_CERT.
- From late starts the spurious paths are long: plain BFS (3M configs) and even BFS restricted to
  abstractly doomed configurations (`prestar.doomed_bfs`, 2M configs) find none for 8002 / 279.
  For 14216 (T0 = 3e4) the doomed BFS finds a 31-step path: real left part `... 1 0^17 1 00 1^6 [head]`,
  the 12-gram conjures a 1 at distance 12 inside the real 0^17 gap -> halts.  Again: exact gap length.
- **`tools_s2/pump.c` (pumping-robustness test)**: simulate T0 steps, find maximal runs w^e (|w|<=4,
  e>=4), rebuild the configuration with w^(e+p) for p in {+-1,+-2,+-3,+-4,+-6,+-12,+60} (or, mode `a`,
  e' = 1..13) and simulate T1 steps.  A halting pumped configuration is a rigorous obstruction: any
  closed language containing it is not a certificate, and a DFA cannot separate w^e from w^(e+p*t)
  for suitable p (pumping lemma).  Self-test: p = 0 must reproduce the real continuation exactly
  (0 failures).  Validation: 5/200 random non-halters have halting pumps (so the test can fire).
  First results (T0 = T1 = 1e6): 28 of the first 98 holdouts have >= 1 halting pump, e.g.
  2968 (odd pumps of a 1^5 run halt in ~1.3k steps, even pumps survive = parity invariant),
  5788 (a (0100)^9 countdown block: +3..+60 all halt at exactly step 65,216 = counters are coupled),
  9169, 696, 7085 (dozens of halting pumps).  Machines with NO halting pump are the only sensible
  targets for deeper regular-language search.  Full run over 608 in progress.
- In mode `a` (exponent set to 1..13) none of 279, 8002, 9785, 14216, 175438 halts within 1e6 steps,
  so single-run length changes are not what defeats the regular abstractions on those; their spurious
  paths are long and multi-site (see doomed BFS above).

### 07:25-07:30 -- status
- Soundness: CEGAR (40 iterations, k=1) on all 6,089 halting machines -> 0 certificates.
- P_runsmod2 (runs mod 2, k=1 j=3..5, k=2 j=2..3, k=3 j=2): 0/608.  P_ngflag1: 0/608.
- 30773 (pumping-robust, F7): tape = (11010)^n [irregular middle] (11011000)^m (periods 5 and 8);
  k=5 macro pds (n-gram j=1,2, runs j=2) at all 5 grid alignments (start steps 0/0/1/3/4, sides L/R)
  and both orientations: all NO_CERT.
- Shape DFAs (`tools_s2/shape_dfa.py`: left DFA from observed left-half shapes, literal cells + w+
  loops, trie from the far-left end, determinized, optional j-gram product): finds certificates for
  toy machines; on 8002 (27-34 states) NO_CERT; on 279 the mirrored shape set blows up in
  determinization (> 20,000 states).  Weak point: unseen shapes fall into one sink class.
- W1 (weighted, 5 variants incl. 1:3:3 and 3:1:1) was too slow (~8 h); stopped after 24 complete
  machines (kept as W1_full5), restarted as W2 with the 3 cheap variants on all 608.
- CEGAR on all holdouts (C1, 300 iterations) ~45 s/machine/orientation and the DFA-learning SAT hits its
  budget around 260 pairs; stopped after 10 machines (C1_partial), to be rerun on the
  pumping-robust subset only.
- `tools_s2/summarize.py` regenerates the coverage table from the logs and re-checks every certificate
  in every .found.jsonl.

### 07:30-07:35 -- referee material, a loader bug caught
- s8-referee reviewed `check_ctl.py` (at 55ea51b): re-derived every condition, "no loophole found by
  reading".  s8 publishes a strong soundness set: 498 directly simulated halters (1e4 .. 4.7e7 steps) +
  326 macro-simulated halters (1e9 .. 1e13 steps); copied to analysis/s2/s8_soundset_strong*.txt and
  merged into analysis/s2/s8_strong_all.txt (824 machines, ids s8_N).
- **Bug found and fixed in my own tooling**: `sweep.load()` took the first token containing '_' as the
  machine; the s8 ids (`s8_1`, ...) contain '_', so the first strong-set run tried to parse the id as
  a machine: every attempt was an ERROR and the sweep still printed "DONE 824 machines, 0 found".
  That run was discarded (it is NOT a soundness result).  Fix: the machine is the first token that
  matches the standard text format (regex); every sweep's DONE line now reports the number of ERROR
  attempts.  Scan of all earlier attempt logs: no other log contains a malformed machine or an ERROR
  status, so the earlier coverage and soundness numbers stand.
- Overlap note: s6/s7 run a cell-level token-n-gram learner (capped run lengths, CEGAR) and ASC
  (shapes with arithmetic constraints); s3 has a symbolic affine-exponent checker.  So I am not
  building a Presburger/symbolic CTL (that is s3's / s6's ground).  My distinct pieces: macro blocks,
  exact pushdown completion of the right side, SAT-learned left DFAs, the pumping test.

### What the negative results do and do not mean (scope of every "0")
- SAT "UNSAT" at sizes (n, m) is a complete negative for all sizes <= (n, m) (a solution can always be
  padded by splitting a state, compatible with the BFS-order symmetry breaking), but ONLY for DFAs
  normalised to d(0, 0-block) = 0 on both sides.  The checker accepts unnormalised DFAs; turning a
  language into a padding-invariant one can enlarge its DFA, so this normalisation is a real (small)
  restriction.  "TIMEOUT" attempts are not negatives.
- Pushdown completion "NO_CERT" is exact for its left DFA with no normalisation: any CTL whose left
  half is classified by that DFA must contain post*(start) of the abstraction, so none exists.
  "TOO_BIG" (saturation over 2-3M transitions) is not a negative.
- TNF "exhausted size s" = no certificate with <= s live states per side (+ dead sink) within the
  defined-transition bound; budget-truncated searches say nothing beyond that.
- Weighted, CEGAR and shape-DFA searches are heuristic: their "none" says nothing complete.
- Every "0 found" depends on the machine list being parsed correctly: see the loader bug above (now
  fixed and every DONE line reports ERROR attempts; all logs scanned).
- 21883 (pumping-robust, simplest two-counter tape `0 1^a (01)^b 0`, later `1 (10)^53 1^52 (01)^10 0 0`):
  full battery (pds n-gram k=1 j=12, n-gram+flag j=10, runs j=4, runs mod 2, k=2 n-gram j=5 / runs
  j=3 at both alignments, both orientations; CEGAR 200 iterations both orientations; shape DFAs):
  all fail.  CEGAR k=2 on 8002 / 14216 (200 iterations): DFA grows 1 -> 7 / 9 states, no convergence.

### 07:50 -- pumping triage, all 608 (analysis/s2/pump_summary.md)
- T0 = T1 = 1e6, single-run pumps p in {+-1,+-2,+-3,+-4,+-6,+-12,+60}: **187 fragile** (>= 1 pumped
  configuration halts within 1e6 steps), **421 with no halting pump**.  Of the 187, 144 are
  *non-locally* fragile (a run >= 50 cells from the head, pumped by as little as +-1, leads to a halt
  >= 1000 steps later; e.g. 7085: run 1,895 cells left of the head, +1 -> halts after 479,190 steps).
- Meaning for the FAR family: rigorous part: no certificate (of any kind) can contain a halting pumped
  configuration.  Heuristic part (NOT a proof): if such pumps keep halting as the run grows over time,
  a fixed DFA cannot separate w^e from w^(e+p) for all large e (pumping lemma), so a regular
  certificate would need the run to stay bounded or be pinned by other context.  One time point was
  tested, so this is evidence, not an impossibility result, that much of the list needs arithmetic
  invariants.
  The 421 "no halting pump" machines are the only reasonable regular-CTL targets (CEGAR running on
  them: C_robust).  Caveat: "no halting pump within 1e6 steps" is not robustness forever, and
  multi-run perturbations were not tested.
- Per family (fragile / no halting pump): F1 15/49, F2 31/77, F3 36/53, F4 2/6, F5 18/29, F6 11/41,
  F7 47/134, F8 27/32.
- Useful to other sessions (s3/s4/s5/s6): each halting pump is an explicit nearby halting
  configuration that any candidate invariant must exclude; the table lists run offset, period,
  exponent, pump and halting step.

### 07:55-08:00 -- normalisation caveat removed at small sizes; a counting correction
- `find_ctl_sat.py --no-normalize` (sweep.py `--no-normalize`): no d(0,0)=0 assumption, the
  empty-side extension cases are encoded explicitly.  Completeness vs exhaustive enumeration over ALL
  DFAs (no normalisation): 250 random cases, 218 both-found / 32 neither / 0 mismatches.
  **A_unnorm: k=1 (3,3), (4,4); k=2 (2,2), (3,3) both sides; k=3 (2,2) both sides: UNSAT on all 608**
  (no timeouts) -> for these sizes the normalisation caveat is gone.  soundA_unnorm: 0 certificates.
- Correction: analysis/s2/sound_all.txt has 6,089 entries but **6,010 distinct machines** (different
  holdouts can yield the same cut-off machine).  Earlier lines saying "6,089 halting machines" mean
  6,089 entries / 6,010 distinct machines.  The s8 strong set has 824 entries, all distinct.
- pump.c label fix: absolute mode printed the list entry instead of the target exponent (results were
  right, labels wrong); restarted the absolute-mode run on the 421 robust machines.
