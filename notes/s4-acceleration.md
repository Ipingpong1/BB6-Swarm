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
