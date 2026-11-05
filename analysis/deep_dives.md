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
- Reading: the halting question for each group is "does the core ever perform X1 in a context where the
  next cell is 1?". Because the excursion times look irregular and the core ratio is non-integer, this
  may well be Cryptid-like; but the single fixed entry context suggests trying a halting-context
  invariant (prove X1 only happens inside a specific periodic block) with CPS/FAR-style methods using the
  core's block structure (block length 4) as the alphabet.
