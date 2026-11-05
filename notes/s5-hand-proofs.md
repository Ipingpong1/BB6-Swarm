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
