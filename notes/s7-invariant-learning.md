# s7-invariant-learning — running log

This brief arrived in the same session as s6-new-method; see `notes/s6-new-method.md` for the
environment problems (missing `tools/tm.py`, holdout file name) and the shared code in `tools_s6/`.

## Plan (from the brief)
1. Build the closure checker FIRST; test it on machines known to halt (it must fail on all of them).
2. Collect configurations from long simulations; learn a pattern language (regex over tape blocks
   with exponents + state + head) covering all of them.
3. Try to prove the learned pattern closed under the step function and halt-free.
4. Report: learned / closure proven / failed and why.

## Log

### 1. Closure checker (built first) — `tools_s6/check_dfa.py`
Language = DFA over {0,1} ∪ {heads (q,b)}; word u h v ↦ configuration 0^∞ u [b] v 0^∞.
Checked exactly: (C0) `A0` ∈ L; (C1) no accepted word has a halting head; (C2) for every accepted
u h v the *in-place* successor word (head moves within the word, extending it by a 0 at an edge) is
accepted. Soundness proof in the file header. Self-contained (no imports of learner code).

Tests (all must be FAIL/no-claim on halting machines):
- Adversarial: every certificate that passes for a machine M was re-checked against all
  single-transition mutants of M that halt (≤10^5 steps): **3000 (halting mutant, DFA) pairs, 0 accepted**.
- Learner run blind on the 300 weak-set halting machines (learner sees only the initial configuration):
  2700 (machine, parameter) attempts, all ended "halting word in learned language", 0 claims.
- Positive control: 200 random 6-state machines that do not halt within 10^5 steps: 200/200 got a
  closed DFA, 200/200 certificates pass the independent checker. (Easy machines; this only shows the
  pipeline works, not that it is strong.)

### 2. Learner v1 — TNG (token n-grams over run-length tokens), `tools_s6/tng.py`
Pattern language = tape halves as sequences of maximal runs `(sym, min(len,K))`, allowed token
n-grams on each side + allowed head contexts (last n-1 left tokens, head, first n-1 right tokens),
all learned from simulation (dense first 3000 steps + 3000 samples up to 2·10^4 steps). Compiled to a
DFA (minimized), closure-checked; on failure the successor word of the counterexample is added to the
data (CEGAR) until closed / a halting word enters L / budget. Parameters tried per machine:
(K,n) ∈ (2,1),(3,1),(2,2),(3,2),(2,3),(4,2),(3,3),(5,2),(4,3), ≤60 s per machine.
