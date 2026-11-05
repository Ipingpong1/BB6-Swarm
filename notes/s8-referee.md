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

## Checker reviews

### s2 `tools_s2/check_ctl.py` (ctl-macro-v1), read in full at commit 55ea51b
Macro-block CTL: tape cut into k-cell blocks at fixed absolute positions; word = (u, (q,side,a), v);
left DFA reads u left-to-right, right DFA reads v right-to-left; ACCEPT is a set of 5-tuples.
I re-derived each condition from the word-level semantics:
* (R)/(L) closure conditions match `lam(u a2)=left[s][a2]`, `rho(x v')=right[r][x]` exactly, including
  the empty-side cases (extension by a 0-block, DFA state 0 = initial). Correct.
* In-block macro step: HALT detected anywhere inside the block; LOOP = repeated (state,pos,cells) which
  is a genuine cycle (the block evolution is closed). Correct.
* Quantification over DFA states reachable from 0 is exhaustive for lam/rho values. Correct.
* START word built from an explicit T0-step simulation, halting there -> INVALID. Correct.
* Parser: '---', 'Z/H' and out-of-range next states all halt. Correct.
Verdict: **no loophole found by reading**. Still to do when certificates exist: fuzz (wrong machine,
one-transition mutation, tuple deletion) and run the search's output on the strong set.

## Audit log

### 2026-11-05 06:02 UTC
Branches: s1-triage, s2-regular-languages, s4-acceleration, s5-hand-proofs. holdout.txt and
PROBLEM.md unchanged on all. No results/*.jsonl anywhere yet. No checkers yet.

## Referee runbook (applied to every NONHALT claim; nothing passes without all of it)

1. **Protected files**: `holdout.txt` / `PROBLEM.md` hashes on the claiming branch match baseline.
2. **Machine is on the list**: claimed machine string is literally in `holdout.txt` (or an explicit
   equivalence to one is given and checked by me).
3. **Checker independence**: the checker must not import or call the decider; it must parse the
   machine from the certificate/claim and use *all 12 transitions*, including treating the undefined
   transition as a halt that the certified set must never reach.
4. **Checker loophole fuzz** (the most likely failure mode):
   a. run checker on (machine, cert) → must ACCEPT;
   b. run checker on (strong-set halter, same cert) → must REJECT;
   c. run checker on (machine with one transition changed, same cert) → must REJECT (nearly always);
   d. run checker on (machine, cert with one element deleted / halting config added) → must REJECT;
   e. read the code for: missing halt check, closure checked only on sampled configs, accepting
      empty certificates, trusting a "steps simulated" field, off-by-one at tape ends, treating the
      undefined transition as a no-op instead of a halt.
5. **Decider on strong set**: `analysis/soundset_strong.txt` → the decider must output no NONHALT.
   Zero tolerance.
6. **HALT claims**: I re-simulate directly with `bbsim` (≤ 1e8 steps) or demand a checked
   acceleration trace.
Verdicts: ACCEPTED (all of 1–5 pass), REJECTED (any violation, with the reason), UNVERIFIED
(cannot run the checker / certificate missing), or PENDING.
