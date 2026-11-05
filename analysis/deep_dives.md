# Deep dives (s1-triage)

Machine-specific observations from direct simulation (`tools_s1/sim.c`) and sweep-event traces
(`tools_s1/trace.c`). Everything here is empirical; no HALT/NONHALT claims.

## 155226 `1RB0LD_1RC1RA_1LD0RB_1LE1LA_1RF0RC_---1RE` — countdown that refills itself

- Sweep-level rule (right-end events, state A): shape `1^x0 0^2 (10)^x1 1^x2 [0]`; per event x1 -= 1
  and x2 += 1 / += 5 alternately (+6 per two events, i.e. two `10` blocks (4 cells) become 6 `1`s)
  => transfer ratio 3 in exponent units, 3/2 in cells.
- Macro configurations (start of each run of that rule), exact on all 17 observed macro steps:
  `(x0, x1, x2) -> (x0 - 1, (3 x1 + x2 - 1)/2 or (3 x1 + x2)/2 by parity of x1, 5 or 7)`.
  x0 is a deterministic countdown: 21 at t≈1e3 ... 4 at t=5.4e8, 1 at ≈8.6e9, 0 at ≈1.4e10.
- Direct simulation to 2^35 = 3.4e10 steps: no halt. Traces show what happens at exhaustion:
  - t=1.72e10: `0^2 (10)^41896 1^101406` (x0 = 0, transfer still running)
  - t=2.95e10: `0^2 (10)^3246 1^217356`
  - t=3.09e10: `1^227085 0^2 (10)^385 1` — the `(10)` block ran out; the unary block (~227k cells)
    now sits in the x0 position and a new `(10)` block is being built: the countdown has been
    **refilled with x0 ≈ 227085**.
- Reading: the macro-of-macro dynamics is "count x0 down while x1 grows x1.5 per step; when the
  count is exhausted, refill x0 from the (exponentially large) block". Halting can only be decided
  at a refill, and the next refill is ~227085 macro steps (time ~ 2.25^227085) away. This is the
  structure of a Cryptid (outcome depends on residues/edge cases at refills that occur at tower-like
  time scales). **Low priority for direct attack; good example of why 'probviously halting'-looking
  countdowns can hide refills.**

## 12189, 92633 — side counters that decrease every macro step but do not halt

Both have a fitted macro map with a side counter strictly decreasing, and were traced beyond the
estimated exhaustion point (12189 to 4.3e9 steps, 92633 to 1.6e9) without halting: exhaustion leads to
another regime (probably a refill like 155226).

## 147121, 16609 — long runs

- 147121 simulated to 2^36 = 6.9e10 steps: no halt (width 281,587; left edge fixed at -539 since 2^31).
- 16609 simulated to 2^33: no halt. 16609, 37988, 59536, 139315 have identical macro-configuration
  sequences (behavioural duplicates; also in the same coarse family).

## Known Cryptids — validation of the transfer-rule detector

| machine | sweep rule (delta, ratio) | fitted macro map |
|---|---|---|
| 9785 Antihydra | (0,-2,+3), 3/2 | x1 even: x1' = 3/2 x1 + 3, x0' = x0 - 1; x1 odd: x1' = (3 x1 + 7)/2, x0' = x0 + 2 (x2 = 4) |
| 24009 (mxdys) | (+6,-4,0), 3/2 | x1 ≡ 0 (4): x1' = 3/2 x1 + 6, x2' = x2 - 1; x1 ≡ 2 (4): 3/2 x1 + 7, x2' = x2 - 2 |
| 166535 (racheline) | (-3,+4), 4/3 | growth x8/3 per macro step, side counter decreasing in 2 of 3 residue classes |

All three are recovered automatically, consistent with the published descriptions
(`C(a,b,c) = $ 1^2a+1 C> 0^2b 1^c 01 $` etc. in sligocki's validator tests).

## The three big core groups (39 machines): 5-state core + rare excursion into the halting state

`analysis/core_groups.json`: machines agreeing on all transitions used > 1000 times in 2^28 steps.

| group (sibling) | size | core table (`???` = varies between members) | rare entry into F | visits to F in 2^29 steps | entry context |
|---|---|---|---|---|---|
| around 65180 (S01) | 14 | `1RB0LC_0RC0RB_1LD0RE_0LE???_1LA0LB_???---` | D1 -> F | 2-7 (65180: t=39735, 6.9e6, 2.29e8, 3.56e8, 4.08e8) | always `0010[0]1010` (state C after F0) |
| around 9129 (S02) | 13 | `1RB0LC_0RC???_1RD0RE_1LE0RA_0LA0LE_???---` | B1 -> F | 2-7 (9129: t=40900, 612167) | always `0100[0]0100` |
| around 13768 (S03) | 12 | `1RB0RC_1LC0RD_0LD0LC_1RE0LA_0RA???_???---` | E1 -> F | 1-6 (13768: t=49250, 1.87e7, 1.89e7) | always `0101[0]0100` |

- In all 39 machines the halting transition is F1 and F is entered only through the one rare transition
  (X1 -> F), always with a 0 under the head afterwards, always in the same local context, at sparse and
  irregular times. Members differ only in what X1 writes/moves and what F0 does on these rare excursions.
- The core's sweep dynamics: one-sided sqrt growth, phase-rotating blocks (`(1000)^a (0001)^b (0010)^c`
  ...), windowed coarse transfer ratio ≈ 8/3 (S02, S03), i.e. non-integer => possibly Collatz-like.
- **Update (2^36, direct simulation of every F0 use):** the entries do not stop, but the context stays
  fixed. Context shown as 6 cells left / head / 6 cells right, state after F0:

  | machine | entries into F up to 2^36 (t) | context at every entry |
  |---|---|---|
  | 9129 | 40,900; 612,167; 47,427,372,048 | `010100[0]010001` C |
  | 13768 | 49,250; 18,721,953; 18,863,923; 18,742,684,923; 18,747,305,091 | `010101[0]010001` C |
  | 95904 | 49,250; 390,893,439; 28,530,702,352 | `010111[0]010001` E |
  | 134083 | 49,250; 5,644,097; 338,646,243; 721,756,932; 5,750,563,490; 25,390,956,309 | `010110[0]010001` E |

  The times agree exactly with the last-use times of the macro simulator's transition counters
  (`analysis/transition_stats.jsonl`), an independent check of those counters. Gaps grow by factors of
  ~15 to ~77,000 (9129), so these are rare overflow-type events of the core, not a transient. Of the 42
  single-context rare near-halt machines, 33 have more entries by 2^36 than by 2^29.
- Reading: the halting question for each group is "does the core ever perform X1 in a context where the
  next cell is 1?". Because the excursion times look irregular and the core ratio is non-integer, this
  may well be Cryptid-like; but the single fixed entry context suggests trying a halting-context
  invariant (prove X1 only happens inside a specific periodic block) with CPS/FAR-style methods using the
  core's block structure (block length 4) as the alphabet.

## 25239 `1RB1LE_1LB1LC_1RD0LE_---0RB_1RF1LA_0RA0RD` and 279 — "exponential counters" that are not clean at the phase level

Both are F2 (integer sweep-level transfer ratio x3), but neither had >= 8 macro configurations in the
original trace window. A shape-change trace (`TRACE_SHAPECHANGE=1`, one event per sweep-rule run) to
2^32 and macro-sim snapshots to 2^36 show that the integer sweep ratio does not make them clean counters:

- **25239**: one block of N ones is split into two counters `1^a 0 1^(N-a)`; the left counter feeds the
  right one at x3 (`a -= 2, b += 6` per two sweeps), so a stage ends with N' = N + 2a. Between x3
  transfers there are redistribution phases with the total fixed and split points that move irregularly
  (N ≈ 13,609: splits 3404 / 10205, 4040 / 9574, 4963 / 8659). Stage totals: 3,032 → 4,538 → 13,608 →
  23,542 → 26,484 → 39,728 → (2^34) 201,8xx → (2^36) 201,8xx; ratios 1.50, 3.00, 1.73, 1.12, 1.50, ...
  From 2^34 to 2^36 (5e10 steps) the number of ones stays at ~201,820 while the four counters change:
  `1^4203 0 1^181819 B> 1^3187 0 1^12609` → `1^20733 0 1^22338 B> 1^106128 0 1^52626`.
- **279**: phase-level configurations `(x0, x1, x2, x3, x4)` of shape `011^n 0111^n 0111^n 0111^n 0111^n`:
  (1767, 2364, 1900) → (1329, 1772, 4280) → (999, 1328, 6068) → refill (7572, 10104, 7420) →
  (5676, 7572, 17540) → (23997, 32004, 25132). x1/x0 stays 4/3 while both shrink by x3/4 per phase and
  x2 grows; then everything is folded back with total x~3. Division by 4 per phase implies residue
  dependence.
- Reading: phase-level dynamics with non-integer factors (3/4, 3/2) and plateaus — the structure seen in
  Collatz-like machines, hidden behind an integer sweep ratio. These are reported as the F2 sub-cluster
  `phase-irregular`; their 'exponential counter' label should be treated as unverified.

## 175628 `1RB1RE_1LC1LB_1LE0LD_1LE1LC_0RF1RA_---1RA` — parity-driven x3/2 counter with an auxiliary list (moved F2 -> F1)
Found by the macro-sim phase batch (stage totals x3/2 at k=12), then re-run with `MACROSIM_K=2`, where the tape is
~15-20 runs of the 2-cell blocks 10 / 11 / 01 and every exponent is an exact block count (macro vs direct
`macrosim check` OK at 1.4e10 steps). To 2^48 (30 s): `analysis/stage_maps/175628_k2.tsv`, 21 recorded stages.
- Tape at a stage start (left edge first): `10^x` (the big counter, 2x cells) then `11^1 01^1 11^1 11^a X^b ...`, a
  short list of small counters ending in the fixed tail `11^1 10^4 11^2 01^1`.
- One stage = the sweep rule 2 cells -> 3 cells (`10 10` -> `11 11 11`, the dynamics.md ratio-3 transfer) run over the
  whole counter, then one sweep converts `11^y` back to `10^(y-2)`. Net: **x' = (3x + c)/2**.
- c over all 19 observed single-stage transitions is a function of (x mod 2, leading auxiliary token X^b):

  | x mod 2 | leading token | c | seen |
  |---|---|---|---|
  | 0 | `10^b` (any b) | +4 | 4 |
  | 0 | `01^b`, b >= 2 | -2 | 3 |
  | 1 | `10^1` or `01^1` | +1 | 5 |
  | 1 | `10^b`, b >= 2 | +7 | 2 |
  | 1 | `01^b`, b >= 2 | -5 | 5 |

  (no even-x stage with `01^1` was seen). The auxiliary list changes every stage (its leading counters drift
  slowly: `01^23` -> `01^21` -> `01^20` -> `01^18`, `10^26` -> ... -> `10^16`), i.e. it is fed by the parity sequence of
  x — structurally like Antihydra's second counter. How the list evolves (and whether it can run out, which is
  where a halt could come from) was not worked out.
- Status: observation over 21 stages / 2^48 steps; NOT a proof of anything. Not in our known-Cryptid calibration list;
  it may well be known elsewhere. Family F1 (Cryptid-like) via the phase-level rule.

## 89641 `1RB1LB_1LC1LA_1RD0LB_1RA1RE_1RF0RD_---1RD` — x5/2 per stage (moved F2 -> F1)
Same pattern as 175628 one ratio up. Sweep rule 4 cells -> 10 cells (the dynamics.md ratio-5 transfer on 2-cell
blocks), run over the whole counter once per stage. At `MACROSIM_K=2` (25 runs; exact block counts) to 2^37,
`analysis/stage_maps/89641_k2.tsv`: the 11^x counter (99.7% of the tape) takes the values 1170, 2930, 7330, 18355,
45895, 114755, 286895, ratios 2.5043 ... 2.5001, i.e. x' = (5x + c)/2 with c = 10, 10, 60 after even x and 15, 35, 15
after odd x; within a parity class c changes with the small side list. Only 7 stages (stage times grow x6.25),
so this is thinner evidence than for 175628. Found by the stage scan (5 stages at k=12, ratios 2.506 .. 2.500),
which was below the 6-stage label threshold; re-checked at k=2. Observation only, no proof.

## 4905 `1RB1RE_1LC1RE_---1LD_1LE0LB_0RF0LD_1RD1RA` — stage multiplier switches between x3/2 and ~x7/4 (lead, F2 unchanged)
At `MACROSIM_K=4` the tape is 4-6 runs to 2^38: one long period-2 run (1010 / 0101) that is converted into a
period-4 run (1101 / 1011 / 0111 / 1110) and back once per stage, plus a secondary run of ~x/6 that splits off and
merges again. Summing counts per rotation class, the counter at the conversion points is 2130, 3195, 4798, 8394,
12595, 22118, 33181, 50155, 95572, 143358: ratios 1.500, 1.502, 1.750, 1.500, 1.756, 1.500, 1.512, 1.906, 1.500. So
each stage multiplies by either 3/2 or about 7/4 (1.906 may be a mis-split stage). The choice is not a simple
function of x mod 4 in this window. Same look in the stage scans of 99408, 79385 (x1.50 interleaved with
x1.72-1.83) and 53489 (F1: x1.25 and x1.50). Plausibly a Collatz-type map with a residue-dependent multiplier;
not worked out, nothing proved. The largest-run stage scan cannot label these (ratio not constant).
