# BB(6) Holdout Swarm — Problem Spec (read this first, every session)

## The goal

BB(6) is the 6-state, 2-symbol Busy Beaver value. To determine it, every 6-state machine must be
proven to halt or to run forever. The bbchallenge community has reduced the undecided machines
("holdouts") to the list in `BB6_holdouts_608.txt` (608 machines, list dated 30 Oct 2026,
counted up to equivalence). Each machine on it has survived every existing automated decider.

**Goal: invent or adapt a method that resolves at least one machine on this list, with evidence a
skeptic can check mechanically.** Resolving even one holdout is real progress. A new *method*
that resolves a whole class is better.

The list has been shrinking fast (≈1,016 in Aug → 797 end of Sep → 608 end of Oct), partly
credited to people using AI solvers. You are competing with active humans and AIs. The cheap wins
are gone; remaining machines need either a new technique or machine-specific insight.

## How we measure whether a method is promising (the fast feedback loop)

1. **Coverage:** run the method over all 608 holdouts. Count machines it claims to decide.
   This takes minutes. A method that decides zero after real effort is a dead end or needs a
   new twist; log that and pivot.
2. **Soundness (non-negotiable):** a decider must never claim NONHALT for a machine that halts.
   - Smoke test: `python3 tools/tm.py soundset 300 sound.txt <seed>` makes random halting
     machines; run your decider on them, write `<machine> <HALT|NONHALT|UNKNOWN>` lines, then
     `python3 tools/tm.py soundcheck <file>`. Any violation = your method is broken.
   - This smoke test is WEAK (its machines halt within ~50 steps). Passing it proves little;
     failing it proves a bug. The referee session (s8) builds a stronger set; use it when ready.
3. **Certificates:** every NONHALT claim must come with a certificate that a *separate* checker
   program can verify without trusting the decider (e.g. a regular language closed under the
   step relation, an inductive invariant with a mechanical check, a periodicity witness).
   A claim with only "my decider says so" counts as UNVERIFIED, not decided.
4. **Halting claims:** a HALT claim needs either a direct simulation to the halting step or an
   accelerated simulation whose acceleration rules are themselves checked.

## Known existing methods (as best we recall; verify against bbchallenge's own repos/wiki)

Cyclers, translated cyclers, backward reasoning, halting segment, bouncers, finite automata
reduction (FAR / closed tape languages), weighted FAR (WFAR), closed position sets (CPS), n-gram
CPS, RepWL, MITM-WFAR, plus class-specific analyses (e.g. counter machines, "shift-overflow
counters", "bell counters"), and individual Rocq proofs. Many remaining holdouts are suspected
"Cryptids": machines whose halting is equivalent to an open number-theory problem (e.g. Antihydra,
Collatz-like). **Do not spend time on known Cryptids** unless you have a genuinely new idea.

Useful public code (clone if GitHub is reachable): the bbchallenge GitHub organisation, and
Rocq formalizations (e.g. busycoq). Reuse their simulators and deciders freely, with attribution
in your notes.

## Rules

1. **Never modify `tools/tm.py` or `BB6_holdouts_608.txt`.** If you think tm.py has a bug, write
   it in your notes and keep working.
2. Work on your own branch `swarm/<your-session>`. Never push to `main`. Never force-push.
3. **Commit and push every ~20 minutes**, even with no results. Sessions can end without warning.
4. Results go in `results/<session>.jsonl`, one JSON object per line:
   `{"machine": "...", "claim": "NONHALT"|"HALT", "method": "...", "certificate": "path or inline", "checker": "path to the checker script", "checked": true|false}`
5. Keep a running log in `notes/<session>.md`: what you tried, coverage numbers, soundness
   results, why things failed. "Method X decided 0/608 because Y" is a valuable result.
6. Do not stop when an idea stalls. After ~15 minutes without progress, log it and move on.
7. Never claim novelty yourself. Novelty is checked by the human tomorrow against the live
   bbchallenge status (machines may have been solved after 30 Oct).

## Network notes

The environment may only reach package registries and GitHub. The holdout list is committed in
the repo so you do not need the wiki. Don't spend more than ~10 minutes fighting network access.
