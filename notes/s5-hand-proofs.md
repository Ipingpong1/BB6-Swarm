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
