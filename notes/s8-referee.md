# s8-referee — adversarial referee log and swarm leaderboard

Role: build a strong soundness set, audit every `swarm/*` branch, re-run every checker,
keep the leaderboard below. Harsh by design: false positives are worse than no results.

## Baseline facts (checked at session start, 2026-11-05 ~06:00 UTC)

* `tools/tm.py` and `BB6_holdouts_608.txt` named in PROBLEM.md **do not exist on any branch**.
  The holdout list is `holdout.txt` (608 lines, `<id> <machine>`). PROBLEM.md's smoke test
  (`tm.py soundset/soundcheck`) therefore cannot be run by anyone; sessions must use their own
  simulators. My replacement: `tools_s8/soundcheck_strong.py` + `analysis/soundset_strong.txt`.
* Protected-file baseline hashes (sha256):
  * `holdout.txt`  a5229ff6abd03dd30c59784c0d4e1465754991d197878c139951860ddcab556a
  * `PROBLEM.md`   8b11af4abab1eac9db298732b5d7243b5d8147c02dfff62846f7c61bf7c4531a
* Audit script: `bash tools_s8/referee_audit.sh` (fetches, checks hashes, lists results/checkers).

## Tools (tools_s8/)

* `bbsim.c` — exact simulator, ~185M steps/s. Validated: BB(2)=6, BB(3)=21, BB(4)=107,
  BB(5)=47,176,870 (same count with `1RZ` or `---` halting: the halting transition counts as a step).
  Modes: sim / batch / firstuse / cutoff / random / mutate.
* `soundcheck_strong.py` — checks a `<machine> <HALT|NONHALT|UNKNOWN>` file or a results jsonl
  against the strong set; any NONHALT on a strong-set machine is a VIOLATION (exit 1).

## Strong soundness set — construction log

Sources (every entry is verified by direct simulation in bbsim; step count recorded):
1. Champions 2–5 states (padded to 6 states with `------`): 6, 21, 107, 47,176,870 steps,
   plus three more verified 5-state long halters: 23,554,764; 11,798,826; 2,133,492.
   (Other 5-state strings I recalled from memory did NOT halt within 1e8 — discarded, not trusted.)
2. "Cutoff" machines: holdout with one transition made undefined, where that transition is first
   used at step s ≥ 1e4 ⇒ halts at exactly s. Only ~80 such machines exist (holdouts use all
   transitions early); they cluster at 13,848 / 24,567 / 39,734 / 40,899 / 49,249 steps.
   Valuable because they are structurally *identical* to holdouts up to one transition.
3. Mutation search: 1–2 random transition edits of holdouts / champions / previous finds, keep
   halters ≥ 1e4 steps. Hill-climbed over generations.
4. Random 6-state machines (low yield, kept for diversity).

## Leaderboard (updated each audit)

| machine | claim | branch | method | checker verdict | referee confidence | problems |
|---|---|---|---|---|---|---|
| (no claims on any branch yet) | | | | | | |

## Audit log

### 2026-11-05 06:02 UTC
Branches: s1-triage, s2-regular-languages, s4-acceleration, s5-hand-proofs. holdout.txt and
PROBLEM.md unchanged on all. No results/*.jsonl anywhere yet. No checkers yet.
