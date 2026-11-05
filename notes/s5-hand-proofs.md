# s5-hand-proofs — running log

Session goal: machine-specific (hand) non-halting proofs for regular-looking holdouts, each turned
into a mechanical check (base case + inductive step over all cases, not only simulated ones).

## Environment observations (skeptic notes)
- `tools/tm.py` and `BB6_holdouts_608.txt` referenced by PROBLEM.md do **not exist** in this repo
  (master @ 54a03be). The holdout list is `holdout.txt` (608 lines, `<id> <machine>`).
  Consequence: the soundset/soundcheck smoke test from PROBLEM.md cannot be run as written; I will
  write my own simulator + checkers and state explicitly what they trust.
- s1-triage branch exists (`origin/swarm/s1-triage`) with `analysis/clusters.md`; used for picking targets.

## Log

### 1. Tooling (tools_s5/)
- `snap.c`, `trace.c`, `simple.c`, `view.py`, `shapes.py`: exploration only (record-event snapshots,
  step traces, low-complexity tape detection, shape/recurrence fitting). Not trusted by any proof.
  Bug found & fixed in `simple.c` output: an odd leftover symbol was printed glued to the exponent
  (`(01)^2` + `0` printed as `(01)^20`). Survey results produced before the fix were re-derived.
- Running sligocki/busy-beaver (Quick_Sim proof system) was **denied by the sandbox policy**
  ("code from external"); I only read its README. All tools here are my own.
- `symcheck.py`: independent symbolic checker (see docstring). Families of parameterized
  full-tape configurations + optional induction lemmas; closure proved by symbolic execution with
  single steps, chain (shift) rule, automatic case splits v=lb | v>=lb+1, and lemma application.
  Self-tests: accepts the 1-state right-runner and a 2-state unary bouncer (1LB1RA_1RA1LB),
  rejects the same bouncer with B1 made halting.

### 2. Target selection (what I looked at and why it was dropped)
All of these turned out to have **Collatz-like / data-dependent phase maps** at the macro level
(i.e. nothing a single affine invariant covers). Listed so nobody repeats the eyeballing:
- 54294 `1RB0RA_...`: tape 1^a 0 1^b 0 1^c; a grows by 2 per doubling of time (exponential
  counter using b as scratch); phases end at a = 2b+3; phase 4 starts at t=4.0e8 with a different
  (binary-counter-like) structure -> cannot follow without acceleration. 48098 looks the same.
- 67116 (+ siblings 70169, 98225, 114477, 132322): (10)^a (1)^3 (01)^b ... (1)^n, one unit moves
  a->b per doubling, n += 3; reset at a=0 rebuilds a larger a. Reset map unknown.
- 16925: single-block events 0 1^n 01 with n = 41,57,77,165,233,297,377,477,1137,1427,2141,
  4243,6365,24233: irregular.
- 50372: (01)^n single-block events n = 24,52,99,163,198,303,618,1246,2493,4957,9792,19180,
  37107,70411: ~x2 with irregular offsets.
- 8002 / 95029: (01)^n C> (10)^m 1 -> (01)^{3n} C> (10)^{m-2n+1} 1 while m allows; overflow
  outcome depends on remainder (e.g. phase starting at (01)^497): base-3 Collatz-like.
- 127123: (01)^n C> (1)^m -> (01)^{2n+2} (1)^{m-2n-2}; overflow outcome depends on remainder.
- 15252: phase starts 1^M with M = 4,12,29,62,120,256,516,1016,2108,...: irregular.
- 164904: right engine irregular at start; later trail with gaps 2*4^k-2 (very regular!) but the
  engine itself is chaotic early on - not followed up yet.
- 31371: (1)^a 0 (1)^b E> -> (a+3, b-2); on overflow a halving cascade (1)^{n/2} 0 (1)^{..}
  driven by the binary expansion: Antihydra-like.

### 3. Automatic attempt: CEGAR edge-family closure (tools_s5/cegar.py) — 0/608
Families = configurations with the head at the edge of the visited region (`L S> 0^inf` /
`0^inf <S R`), seeded from the last 40 edge events of a 20k-step simulation; symcheck (goal_mode
edge, no lemmas, budget 4000) runs each family to its next edge configuration; unmatched results
are generalised (each symbolic exponent → fresh variable, lower bound = provable minimum) and merged
into same-shape families; repeat (max 60 iterations / 40 families). Only a final symcheck.check()
success counts (re-checked from the serialised certificate).
- Sanity: verifies 1LB1RA_1RA1LB and 1RB0LA_1LA1RB; reports HALT for the BB(4) champion; FAILS on
  the BB(5) champion (as it must).
- **Coverage on the 608 holdouts: 0 verified.** Failure breakdown: case-split depth exceeded 264,
  too many families 210, step budget exhausted 94 (exponential counters: inner loops need
  induction lemmas), iteration limit 30, base mismatch 8, timeout 1, and 1 where the generalised
  family provably reaches the halting transition (1RB1RD_1LC---_1RF0LD_0RE1LC_1RA1RF_1RE0LF;
  generalisation lost a needed relation, not evidence of halting).
  Reading: no holdout is a lemma-free multi-phase "edge bouncer". Expected, because such machines
  are what bouncer-type deciders catch.

### 4. symcheck extensions (all re-tested on the regression certs after each change)
- Pattern exponents may be affine in several pattern variables (solved left to right, exact
  division, at most one unknown per token). Partial consumption of a symbolic token when the
  needed count is known and provably available. Assembling a word copy may peel a provably
  non-empty symbolic token (identity `(w)^e = w (w)^{e-1}`).
- Lemma goals are compared after re-orienting the head notation (`L x <S R` == `L S> x R`). Before
  this, a proven-reachable goal written in the other notation was missed (incompleteness, not
  unsoundness).
- Zero-step lemma instances (e.g. an induction base j=0) are not applied, since they looped forever.
- EXPERIMENTAL, off unless the certificate sets `"accelerate": true`: on-the-fly rule acceleration.
  It detects a repeated shape with constant exponent deltas, proves `P(y) ⇒ P(y+d)` for all y by
  symbolic execution, then applies it t times (t computed exactly with residue splits, minimum
  must be provable). It finds and proves real inner-loop rules on 127123, but top-level search
  is still too slow. Not used by any result here.
- `tools_s5/lemmatest.py`: independent concrete cross-check of lemmas (random admissible values,
  random context on open window sides, closed windows compared up to translation).
  While building it I briefly suspected a soundness bug (a symbolic intermediate configuration
  "not reached" concretely); it was my search's absolute-position assumption. With
  translation-aware comparison all lemma instances agree.

### 5. Deep dive: 127123 (notes/s5-proofs/127123.md)
Proven for all n>=1, k>=0 (symcheck + concrete cross-check):
`$ C> (01)^n (1)^{2n+k+2} $ ⇒ $ C> (01)^{2n+2} (1)^k $` (two lemmas, one by induction).
This is the exponential-counter phase rule. The overflow/reset map (m < 2n+2) is not decoded, so
**no NONHALT claim**.

### 6. 127123 reduction (update)
9 lemmas proven (`notes/s5-proofs/127123_lemmas.json`, run `python3 tools_s5/symcheck.py` on it):
phase start, doubling, overflow remainder 0, overflow even remainder, and **remainder 1 ⇒ HALT**
(new `halts` lemma kind, documentation only). Consequence: 127123 halts at the end of the phase
started at M iff M ∈ H = {2^{J+3}−2J−6} (verified by simulation for M ≤ 130), plus the undecoded
odd-remainder overflow G. Simulation shows G can map into H (P(32) → P(114) → halt), so the orbit
question is genuinely arithmetic. symcheck changes this round: matcher tries right-then-left
order and enumerates all matches (the first non-trivial one wins); new HaltReached /
`halts: true` lemma kind. Regression certs still pass.

### 7. Soundness testing of symcheck (honest status: WEAK)
- `tools_s5/soundtest.py`: random 3/4/5-state machines + single-transition mutants of the BB(4)/BB(5)
  champions; for machines that halt at >= 15 steps, certificates are guessed by autofam from
  prefixes of the run and must all be rejected. 5 s per certificate.
- First design bug: random 3-state machines essentially never halt late (0 of 12,714 halted after
  >= 40 steps), so the first runs tested nothing. Fixed by adding champion mutants.
- Result so far (seed 11, 4 states): 60 guessed certificates for halting machines, **0 wrongly
  accepted**. But they come from only **2 distinct halting machines** (halt at 45 and 53 steps),
  so this proves little. 16 of 30 random non-halting machines got verified certificates (the
  checker is not vacuous). More seeds were still running at session end
  (`$SCRATCH/soundtest2.out`, not committed).
- Stronger evidence for the specific 127123 lemmas: independent concrete cross-check
  (`lemmatest.py`, 30-40 random instances per lemma, random context), plus direct simulation of the
  predicted halting set (M <= 130).
- **A referee should still re-check symcheck by hand**, especially `match_side` (partial
  consumption, peel-while-assembling), `try_chain` rotation, `canon`, and the induction-hypothesis
  restriction in `try_lemmas`. Acceleration code is experimental and unused.

## Summary of this session's results
- NONHALT/HALT claims: **none** (`results/s5-hand-proofs.jsonl` is intentionally empty).
- Best partial result: 127123 reduced to "does the phase orbit 6, 21, 30, 65, 126, 316, 12461, …
  ever hit H = {2^{J+3}-2J-6}", with every branch except the odd-remainder overflow G mechanically
  proven (incl. the halting branch). Next step for a successor: decode G as lemmas
  (notes/s5-proofs/127123.md §5).
- Negative results: all "regular-looking" machines surveyed (list in §2) are Collatz-like at the
  phase level; lemma-free CEGAR edge-family closure decides 0/608.
