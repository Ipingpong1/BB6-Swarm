# s7-invariant-learning — running log

This brief arrived in the same session as s6-new-method; see `notes/s6-new-method.md` for the
environment problems (missing `tools/tm.py`, holdout file name) and the shared code in `tools_s6/`.

## TL;DR (read this first)
- Closure checker built first (`tools_s6/check_dfa.py`), adversarially tested: 3000 (halting machine,
  closed DFA) pairs, 0 accepted. Learner TNG + CEGAR; second learner ASC (block-exponent patterns with
  linear/mod-12 constraints, `tools_s6/check_asc.py`).
- Holdouts: patterns learned for 608/608 (TNG) and 217/608 (ASC, bounded shape sets);
  **closure proven for 0**. Failure reasons per machine in `results_s6_raw/summary_608.tsv`.
- Soundness: 0 claims in all blind runs on halting machines (weak set and holdout mutants).
- `results/s7-invariant-learning.jsonl` is empty on purpose.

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

Soundness of the learner itself (claims are only made when the learner's own closure check passes;
the independent checker is run on every certificate as a second gate):
- blind on 150 holdout-mutants that halt after 300–90k steps (learner sees 200 steps):
  **1350 attempts, all "halting word in learned language", 0 claims, soundcheck violations: 0.**

### 3. Learner v2 — block-exponent patterns with arithmetic constraints = ASC (see s6 notes)
The brief asks for "a regular expression over tape blocks with exponents, plus head position and
state". TNG's tokens have *capped* exponents (regular). The literal version with *variable*
exponents is the s6 ASC prover: a pattern is a macro-run shape `0^inf B1^x1 ... <q ... Bm^xm 0^inf`
learned from simulation, with linear constraints and residues mod 12 on the exponents mined from
the observed configurations, and closure proven by symbolic macro steps + Houdini. Certificates are
checked by `tools_s6/check_asc.py`.
"Pattern learned" for ASC = the shape set observed in simulation is bounded: 217/608 machines have
<3000 shapes in 3·10^4 macro steps at the best block size (k ≤ 4); the other 391 keep producing new
shapes (lists of counters / binary counters / irregular), so no finite pattern set was learned.

### Interim results on holdouts
- TNG: **608/608 processed, 0 closed** (pass 1 complete); failure reason for every
  (machine, parameter) pair: "halting word in learned language" (the least TNG-closed language
  containing the data contains a halting configuration) or CEGAR budget.
- ASC: **217/217 bounded-shape machines processed, 0 closed**; 391 have no bounded pattern.
- Diagnostic (`tools_s6/witness.py`): for 87254 and 70028 there are configurations with an *observed*
  shape whose counts satisfy every constraint mined from the data (bounds, differences, ratios,
  affine hull, residues mod 12) and which halt (after 2919 and 85218 steps). So no invariant in the
  learned template language can work for these two; their non-halting depends on a non-linear
  property of the counts they actually reach (both run doubling phases `c -> 2c+2` whose remainder
  decides the next phase).

### 4. Variant TNG-mod (run-length classes carry length mod M once past K)
Motivation: holdout 9074 (s1 cluster C16 "clean binary counter") has a long unary run `1^n`
(n = 53, 57, 61, ... grows by 4) next to a digit region; capped tokens cannot see n mod 4.
Implemented (`TNG(..., M)`: class = c if c < K else K + (c-K) mod M; DFA counts mod M past K).
Result on 9074: (K,n,M) in (2,2,1..4), (3,2,4), (2,3,4), (3,3,4), (4,2,8), (3,2,12): all
"halting word in learned language". Diagnosis: the residue of the unary run is not what lets the
machine avoid halting (or not alone); the digit region's language is the obstacle.

## Summary (s7) — learned / proven / failed-and-why

Per-machine table: `results_s6_raw/summary_608.tsv` (columns: id, machine, s1 family, min #shapes,
TNG outcome, ASC outcome, witness). Regenerate with `python3 tools_s6/summarize.py`.

| | TNG (regular patterns over run tokens, capped exponents) | ASC (block-exponent patterns, linear + mod-12 constraints) |
|---|---|---|
| pattern learned | 608/608 (always: the n-gram language of the observed data) | 217/608 have a bounded learned shape set (<3000 shapes in 3·10^4 macro steps at some k<=4); 391 do not at any k in {1..6,8,10,12,16} |
| closure proven | **0** | **0** |
| failed, why | every (machine, setting): the least closed TNG language containing the data contains a halting configuration ("halting word in learned language") | halting branch feasible after Houdini pruning (template invariants not inductive), or node/time budget; for 62/217 a *data-consistent* halting configuration exists (`witness.py`), proving that no invariant in the learned template language can work for them; for 131 others ASC hit only time/node limits (inconclusive; big-budget rerun started) |
| checker | `check_dfa.py` (independent) — adversarially tested, 0 false accepts | `check_asc.py` (independent) — caught one plumbing bug (safe direction) |

Honest assessment: data-driven invariant learning works as advertised on the machines that existing
deciders already handle (BB(5) bouncers / RepWL machines / random machines), and every certificate
it produces is independently checked. On the 608 holdouts the learned patterns are never closed.
The witness diagnostic explains why for 62 of the 217 bounded-shape machines: their reachable counts satisfy
non-linear relations (doubling/tripling phases whose remainder decides the next phase), so any
invariant learned from linear/regular templates contains halting configurations. Several look
Collatz-like even when s1 labels them otherwise: 87254 and 70028 (labelled bouncer-like /
conservative) have witnesses; 8002 has none and is judged Collatz-like only from its phase structure
(c -> 3c+2 phases with a remainder), which is weaker evidence.

### TNG pass 2 (larger settings, partial; stopped to give CPU to the ASC big-budget rerun)
25 of the 200 F3/F6/F8 machines, settings (K,n,M) in (6,2,1), (3,4,1), (4,2,4), (3,3,6), (6,3,1),
(4,3,12), (4,4,1), (8,3,1): **0 closed**. Every setting ends "halting word in learned language",
except 10 attempts where the DFA exceeded 60000 states ("dfa too big", all with M=6/12).
