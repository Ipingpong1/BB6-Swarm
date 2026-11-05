# s4-acceleration notes

Session: s4-acceleration. Branch: `swarm/s4-acceleration`. Job: accelerated simulation aimed at the HALTING side.

## Environment observations (2026-11-05)
- `tools/tm.py` is not present in the repo (also noted by s1-triage). Holdout list is `holdout.txt`
  (608 lines `<id> <machine>`); treated as read-only.
- sligocki/busy-beaver cloned (read-only reference) into the scratchpad. Installing its deps / running it
  was refused by the sandbox permission classifier ("code from external"), so I do NOT run it. I write my
  own simulator; design ideas (macro machine with chain steps, rule proving by symbolic simulation on
  generalized repetition counts) follow Marxen–Buntrock macro machines and sligocki's Proof_System,
  credited here.

## Log

### 05:55–06:50 — engine (tools_s4/accel.py)
- Macro machine (block size k, grid offset) + RLE tape + chain steps + proven Diff rules:
  stripped local windows (radius 1,2,3,4,6 blocks) are logged every loop; when the same window
  repeats with the same loop delta AND the same count deltas, the configuration is generalised
  (counts >= 2 -> x+c) and simulated symbolically for delta loops; a count can only be decremented
  when provably >= 1, reading past the window fails. Untouched far blocks are trimmed (local rules).
  Level-1 rules are tightened from the proof's minimum constants; level>=2 rules (whose proofs
  apply earlier rules symbolically with an affine number of applications) are tightened by
  re-proving with smaller start counts. Steps tracked as exact polynomials (Fraction coeffs,
  Faulhaber sums), so the step count of every accelerated run is exact.
- Block size/offset: direct sim 2e5 steps, rank (k<=12, offset) by RLE compression ratio, race top
  candidates 1.5 s each, continue the best one.
- Pre-check that cut failed proof attempts ~100x: from a per-loop record of stack heights, skip a
  proof when the interval touched more blocks than the window holds.

### Validation on known halters (independent of the holdouts)
- BB(2), BB(4), BB(5) champion: exact steps/ones (6/4, 107/13, 47,176,870/4098).
- `1RB0LF_0RC0RD_1LD1RE_0LE0LD_0RA1RC_1LA1RZ` (Ligocki 2007): HALT, S = 3.0023e1730, ones = 1.2914e865
  (matches the published values), ~1 s, 4 rules incl. one level-2 rule.
- `1RB0LD_1RC0RF_1LC1LA_0LE1LZ_1LA0RB_0RC0RE` (file 6x2-e21132-Pavel in sligocki's repo): HALT,
  S = 3.80914e21132, ones = 3.18711e10566 in 26 s.
- `1RB1LE_1RC1RF_1LD0RB_1RE0LC_1LA0RD_1LZ1RC` (e36534): only reached 1e31610 steps in 120 s (needs longer).

### Certificates + independent checker (tools_s4/check_cert.py)
- Certificate JSON = machine, k, offset, initial direct-sim length, list of rules (window with
  fixed/var blocks + mins, diffs, loop count, proof script = which earlier rule is applied at
  which loop). The checker shares NO code with the prover: own base-TM/macro transitions, own
  affine expressions, own symbolic simulation, own step sums (Newton forward differences instead
  of Faulhaber). It verifies each rule for all y >= 0, then replays the run greedily with the
  verified rules and reports HALT with exact steps/ones (or NONHALT if a verified rule with no
  decreasing count matches).
- Checked: BB5 (exact 47176870/4098), e1730 machine and e21132 machine: verified all rules,
  exact step counts equal to the prover's.

### 06:30–07:00 — residue-split general rules ("Collatz rules"), speedups
- Main loop optimised ~5x (stripped keys built once per loop and sliced).
- New rule type GRule: when a window repeats with the same loop delta but NON-constant count deltas,
  the counts are generalised as m*y + c (m inferred from sub-rule applications whose iteration count
  is not affine, e.g. a block consumed 2 or 3 cells at a time), the window is run symbolically, and
  the end counts must be affine in the y's (provably >= 0). Applied once per loop. Pure diff-form
  results are rejected (left to Diff rules). Proof time is capped at ~15% of run time.
  Examples found automatically:
  - Antihydra 9785: `1^(y+1) 0 1^(2z+3) B> 1^(2w+4)` -> `1^y 0 1^3 B> 1^(3z+3w+9)` and
    `1^(y+1) 0 1 0 1^(2z+1) B>` -> `1^(y+3) 0 1 0 1^(3z+5) B>` (the known Antihydra map).
  - 17454: `10^(3y+6)` -> `10^(8y+20)` (x8/3 map with mod-3 residues).
  Steps reached in 10 s: Antihydra 1e14909 (was 1e8281 with diff rules only).
- check_cert.py extended to GRules (start counts mod*y+min, end expressions verified exactly).
  e21132 machine now halts via 1 GRule + 1 Diff rule in 7594 loops; checker verifies both rules and
  reproduces the identical exact step count (3.80914e21132).
- `1RB1LE_1RC1RF_1LD0RB_1RE0LC_1LA0RD_1LZ1RC` (Kropitz 2010 record): HALT, S = 7.41207e36534,
  ones = 3.51474e18267 (matches the published S > 7.4e36534, Sigma > 3.5e18267); 6 Diff + 1 level-2
  GRule; check_cert.py verifies all 7 rules and the exact step count in 1.7 s.
- Validation certificates (known record machines, not holdouts) in `analysis/s4_validation_certs/`:
  `python3 tools_s4/check_cert.py analysis/s4_validation_certs/e36534.json`.
- Step sums now evaluated with integer polynomials (precomputed per rule): Antihydra 1e25145 in 20 s.

### 07:00–07:10 — fixes found while validating; certificate = rules + application log
- Regression found on 12189 (a GRule that resets a block to a constant pre-empted a cheaper diff rule
  and was applied 3e6 times): fixed by (a) logging configurations at rule-application loops too (so
  rule-only cycles can be generalised), (b) GRules usable as sub-rules inside proofs, (c) retrying a
  diff proof with a block fixed when that block ends at its start constant, (d) geometric re-proof
  tightening of meta-rule minimums, (e) deduplicating GRules / skipping GRule proofs where a rule
  already applies. 12189: 1e232 steps in 20 s (old code 1e155); 279: 1e457 in 15 s.
- Checker efficiency issue (NOT a soundness issue): with greedy application the checker sampled
  the e1730 trajectory at different phases than the prover and missed the phase where a bouncer rule
  fires (verified: on all 137 common step counts the two configurations were identical). Fix: the
  certificate now includes the prover's application log [loop index, rule]; the checker replays it
  exactly and REJECTS if a logged rule does not match. Re-verified: BB5, e1730, e21132, e36534 all
  HALT with exact step counts in <= 130k loops.
- Tamper tests: (1) a rule's diff changed, (2) a GRule end expression changed, (3) a log entry
  shifted by one loop -> all three REJECTED by check_cert.py.

### Soundness tests (tools/tm.py absent -> own sets; current code)
- Weak set (like tm.py soundset): 3000 random 6-state machines with one '---', 988 halt within 1e5
  steps (all within 23 steps); first 400 x 4 macro settings: **1600/1600 exact HALT matches, 0 violations**
  (`analysis/s4_soundness/rand6_halt400.txt`, `tools_s4/soundtest2.py`).
- Stronger set: all single-transition mutants (6255) of 60 known long-running 5/6-state halters
  (sligocki Machines/), direct C simulation (`tools_s4/directsim.c`) to 1e7 steps -> 25 machines halting
  after 1e3..2.1e6 steps (`analysis/s4_soundness/mutant_halters.txt`). Each run with 4-7 macro
  settings, 3 s: **121 exact HALT matches (steps and ones), 16 did not reach the halt, 0 violations**
  (no INF claim, never passed the halting step).
- Known record halters: BB5, e1730, e21132, e36534 machines -> exact published values, checker agrees.
- NONHALT path: small random 4-state machines where the prover reports INF_RULE: 8/8 certificates
  verified by check_cert.py (translated cyclers / growing counters with all diffs >= 0).
- Checker tamper tests: 3/3 rejected.

### Pass 1 over all 608 holdouts (code as of ~06:28; race block sizes 1.5 s each, 10 s main run)
- **0 HALT, 0 NONHALT (INF) out of 608.** Summary: `analysis/s4_pass1_summary.jsonl`.
- Steps reached (decimal digits): <=9: 349, 10-11: 120, 12-30: 46, 31-100: 10, 101-1000: 31, >1000: 52.
  So ~57% of the holdouts are NOT accelerated at all by this method (irregular tapes, nothing for the
  local-window prover to generalise); for them direct simulation is just as good.
- 139 machines reaching >= 1e12 steps were re-run deeper with the current code (see deep runs below).

### Lead: 155226 `1RB0LD_1RC1RA_1LD0RB_1LE1LA_1RF0RC_---1RE` (s1's "countdown that refills") — 2nd refill reached
- s1 found the first refill at ~3.09e10 steps with countdown x0 ~ 227085, next decision point
  estimated at ~2.25^227085 ~ 1e80000 steps. With k=2/off=1 my simulator gets there in ~6 minutes:
  the countdown (block `11^x0`) runs 61175 (t=60 s, 4.9e36890 steps) -> 12757 -> 2812 -> 0, and at
  ~2^265693 (~10^79983) steps the tape is `00^inf 11^2.815e39990 00^1 10^7.9e13320 11^1 B> 10^1 11^1`:
  **no halt at the second exhaustion; the countdown is refilled with x0 ~ 2.8e39990** (log:
  `analysis/s4_155226_watch.log`). Next decision point ~1e39990 macro steps away: out of reach for any
  simulation; this machine is a Cryptid-type (refill/countdown with Collatz-like x1.5 growth).

### Lead: 127123 `1RB0RE_1LC0RA_1RF0RD_---1LE_0LB1LE_1LE1RC` (s5-hand-proofs' reduction)
- s5 proved: halts iff the phase-start sequence M hits H = {2^(J+3)-2J-6} (modulo an undecoded
  odd-remainder branch); simulated to 2e10 steps.
- My k=2/off=1 accelerated run: **no halt within 2.8e373 steps (60 s)**; the record configurations
  `$ D> (10)^n 1^m 10 $` reproduce s5's records exactly (e.g. phase M=12461: (12,12440),(28,12410),...,
  phase M=16735), later phases reach m ~ 1.7e77. Since every applied rule is proven halt-free for all
  parameter values, this also means no phase start (including the undecoded odd-remainder branch)
  led to the halting transition anywhere below 2.8e373 steps. (`tools_s4/phase127123b.py`.)

### cmacro.c — fast C block-macro simulator (no rules) for the non-accelerated majority
- Pass-1 cross-tab with s1 families: accelerated (>=1e12 steps) / not: F1 Collatz-like 52/12,
  F2 exp-counter 51/62, F3 log-counter 0/89, F5 cubic 21/24, F6 bouncer 11/38, F7 list-of-counters
  4/177, F8 irregular 0/59. The local-window prover cannot capture whole sweeps over a growing list
  of counters (F7) or binary-counter carries (F3).
- `tools_s4/cmacro.c`: macro machine + chain steps in C, exact 128-bit steps. Validated: BB5 exact for
  k=1..4; s8's macrosim-verified halters: 19/20 reproduced with identical step counts (6.07e9..3.08e11),
  1 ran out of time. ~1.5e8 loops/s, i.e. 3e8..2e9 base steps/s on holdouts.

### Checkable lower bounds ("no halt before S steps")
- check_cert.py now also accepts certificates of RUNNING simulations (claim RUNNING + loops_total):
  it replays exactly the prover's loops with verified rules and prints
  `RESULT NO-HALT-BEFORE: the machine does not halt within the first S steps` with S exact.
  (Sound for the same reason as HALT replays: every step is either a TM macro step or an application
  of a rule verified for all parameter values.)
- **127123: certified no halt within the first 1.73326e369 steps** (4 rules, 2,652,952 loops; checker
  25 s): `python3 tools_s4/check_cert.py analysis/s4_certs/127123_nohalt_before_1.7e369.json.gz`.
- s8-referee's strong macro set (`analysis/soundset_strong_macro.txt` on swarm/s8-referee: halters at
  6e9..1.3e13 steps): accel.py with 4-7 macro settings x 3 s each: **276 exact HALT matches, 269 did not
  reach the halt in 3 s, 0 violations** (no NONHALT, never passed the halting step).
- s8-referee independently ran `tools_s4/pipeline.py` on their strong soundness set: 388 HALT (all step
  counts equal to their exact counts), 32 RUNNING, 0 NONHALT; and reviewed every revision of
  check_cert.py (diff rules, general rules, general self-loop NONHALT, NO-HALT-BEFORE) as sound
  (see notes/s8-referee.md on swarm/s8-referee).

### 07:50 regression found and fixed during deep runs
- 13743 reached only 1e15 in the deep run vs 1e813 in pass 1: a wide GRule (6 blocks on the left)
  pre-empted the diff rule that should be proven on top of it, because the touched-extent pre-check
  needed a window radius of 7 > the largest radius 6. Added radii 8 and 12. 13743 now 1e1082 in 15 s.
  Deep runs restarted for the remaining machines (+ re-run of 4 machines whose deep result was not
  better than pass 1: 74998, 13743, 159080, 35366). Soundness re-checked on the mutant set after the
  change: 121 exact HALT / 16 short / 0 violations; BB5 certificate round trip exact.
- Resource note: deep runs use a 100 s wall-clock budget per machine; during the first 60 machines
  the CPU was shared with other jobs (~25-60% CPU each), so their reach is somewhat lower than
  nominal. `nice` is not honoured in this VM; I pause the cmacro batch with SIGSTOP while deep runs run.

### Lead: 74998 `1RB0LC_0LC0RF_1RD1LC_0RA1LE_---0LD_1LF1LA` — frozen block + x3/2 iteration
- Pass 1 picked k=1 and stalled at 1e892 (a `(01)^n` region appears later). With k=2/off=0:
  6.3e28125 steps in 90 s. Tape `... 11^x 01^(1.436e445) 0^inf`: the `01^(1.436e445)` block, created in
  an earlier phase, is never touched again; the dynamics is a x3/2 transfer (rules x-2/y+3) on the
  `11^x` block next to it. Collatz-like; the question is what happens if the head ever enters the frozen
  block (it never did up to 6e28125 steps).
- **155226: certified no halt within the first 1.90259e79981 steps** (2 rules, 6,008,771 loops),
  i.e. past its second countdown exhaustion/refill: 
  `python3 tools_s4/check_cert.py analysis/s4_certs/155226_nohalt_before_1.9e79981.json.gz`
  (checker replay ~20 min; the exact step count has 79,982 digits).

### 08:20 deep runs, first round (139 machines, 100 s wall each, shared CPU) — and a throttle bug
- Result: **0 HALT, 0 INF** on all 139; reach median 1e613, max 1e68913 steps; 49 machines with proven
  residue maps. Report `analysis/s4_deep_runs.md` (+ `.jsonl`).
- Bug found by checking each deep result against pass 1 (9146: 1e19 in the deep run vs 1e182 in pass 1):
  the CPU budget for GRule proofs (15%) was computed against the elapsed time of the current `run()`
  call, so in chunked runs (deeprun.py: 10 s chunks) GRule proofs were effectively disabled after the
  first chunk. Fixed (cumulative CPU time); all time limits are now CPU-time based
  (`time.process_time`) so CPU sharing does not shrink the budget. 9146 chunked 4x5 s: 6.5e310.
  Halting regression (BB5, e1730, e21132 incl. checker) unchanged/exact.
- Deep runs restarted for all 139 machines with the fix (round 2, 100 CPU-s each).

### cmacro pass over the 469 non-accelerated holdouts (pass-1 reach < 1e12), 30 CPU-s each
- **0 HALT, 0 INF, 0 overflow; all 469 still running.** Steps reached: min 4.3e9, median 4.2e10,
  max 8.6e17 (35 machines below 1e10). Per s1 family (median): F1 3.5e10, F2 5.3e10, F3 1.4e10,
  F4 1.9e10, F5 7.6e12, F6 5.5e10, F7 6.3e10, F8 2.6e10.
- Compared with the other direct/accelerated runs in the swarm (s1: 2^28..2^31; s8: 1e8; s6: median
  1e8), this pushes the "no halt below N" frontier of the hard majority by ~20-150x. It is NOT a
  certificate (cmacro is validated: BB5 exact, 19/20 of s8's macro-verified halters exact, but the
  runs are not independently replayed). Any halt there would have been re-verified by direct simulation.
- Files: `analysis/s4_cmacro_pass.txt` (raw: id k off machine status steps loops blocks),
  `analysis/s4_cmacro_pass.md` (table).

### Deep runs, round 2 (fixed throttle, 100 CPU-s each) — final
- **139/139 still running: 0 HALT, 0 INF.** Best of both rounds: reach min 1e14, median 1e1733, max
  1e68913 steps (51 machines > 1e10000). 54 machines with proven residue/affine macro maps.
  Report: `analysis/s4_deep_runs.md`, data `analysis/s4_deep_runs.jsonl` (per machine: final tape,
  GRules, top rules, time series).
- Proven map ratios (growth factor of the main counter in a GRule; "rule exists", not a complete map):
  3/2: 16 machines (incl. 9785 Antihydra, 24009, 116538, 48709, 89542, 175628, 38519, 20053, 55074, ...),
  8/3: 166535, 103424, 104936, 58362; 10/3: 116343, 145615, 47099, 78977 (a sibling-like family);
  4/3: 48788, 141950, 152969; 3/4: 96840, 134427, 36498; 5/2: 101957 (= s3's t=0 case 5N/2);
  2/3: 15414; 31/10: 66813.

## SUMMARY (s4-acceleration) — for the human reviewer

**Bottom line: no holdout was found to halt, and I make no HALT/NONHALT claim on any holdout**
(`results/s4-acceleration.jsonl` is empty on purpose). What this session delivers:

1. **Accelerated simulator with proven rules + independent checker** (`tools_s4/accel.py`,
   `tools_s4/check_cert.py`, see `tools_s4/README.md`). Diff rules (iterated in closed form, nested
   levels), residue-split general rules (exact Collatz-like maps), exact step counts. Validated by
   reproducing published records exactly, with checker-verified certificates in
   `analysis/s4_validation_certs/`: BB(5) 47,176,870/4098; Ligocki 2007 S=3.00232e1730;
   e21132 machine S=3.80914e21132; Kropitz 2010 S=7.41207e36534, Sigma=3.51474e18267.
2. **Soundness**: 0 violations on: 1600 random-halter runs; mutants of known long halters (121 exact
   HALT); s8's strong macro set (276 exact HALT at 6e9..1.3e13); s8's own run of my pipeline on its
   strong set (388 exact HALT, 0 NONHALT). Tampered certificates are rejected. s8-referee reviewed the
   checker (all revisions): no loophole found.
3. **Coverage of all 608 holdouts (no halt anywhere):**
   - pass 1, all 608, ~10 s each (`analysis/s4_pass1_summary.jsonl`);
   - deep accelerated runs of the 139 accelerable machines: median 1e1733, max 1e68913 steps;
   - cmacro over the 469 non-accelerated machines: min 4.3e9, median 4.2e10, max 8.6e17 steps
     (~20-150x beyond the other sessions' direct runs).
   These reach figures are prover/cmacro outputs, NOT certificates.
4. **Certified lower bounds** (re-checkable with check_cert.py, exact step counts):
   - 127123: no halt within the first 1.73326e369 steps (s5's phase-reduction machine);
   - 155226: no halt within the first 1.90259e79981 steps, i.e. past its second countdown refill;
   - 101957: no halt within the first 8.35537e61154 steps (s3's reduction: halts iff the orbit of 5
     under g hits 2^k-1; the orbit therefore avoids 2^k-1 for every round reached in this range).
5. **Leads** (structure, not proofs): 155226 refills its countdown with x0 ~ 2.8e39990 instead of
   halting (next decision point unreachable); the proven residue maps listed above (x10/3 family
   116343/145615/47099/78977 looks new); 74998 has a frozen `01^(1.4e445)` block next to a x3/2
   iteration; 24009's side counter drifts at ~-0.75/iteration from 1.05e8 (halting would need ~1.4e8
   more x3/2 iterations on 1e7-digit numbers).
6. **Failure modes / limits** (important): the local-window prover does nothing for ~57% of holdouts:
   F3 log counters (0/89 accelerated), F7 lists of counters (4/181), F8 irregular (0/59). It cannot
   capture a sweep over an unbounded list of counters or binary-counter carries. For Collatz-like
   machines, reach is limited by big-integer arithmetic (quadratic), far below specialised Cryptid
   searches (e.g. Antihydra is known far beyond my 1e51401 steps).
- Caveat on the map ratios < 1 (3/4: 96840, 134427, 36498; 2/3: 15414): these GRules are transfers,
  e.g. 96840 `11^(y+1) ... 11^(4z+11)` -> `11^(y+z+5) ... 11^(3z+8)` (one block loses z, another gains
  z) — conservative redistribution, not a shrinking countdown, so not a halting lead by itself.
- **101957: certified no halt within the first 8.35537e61154 steps** (6 rules, 148,527 loops; checker 2.4 min):
  `python3 tools_s4/check_cert.py analysis/s4_certs/101957_nohalt_before_8.4e61154.json.gz`.
