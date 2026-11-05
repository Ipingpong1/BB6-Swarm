# s6-new-method — running log

Session also received the **s7-invariant-learning** brief mid-turn (same session). Because S7's
approach (learn a pattern invariant from simulation, then prove closure) is one of S6's own example
ideas, this session does both. Code lives in `tools_s6/`; the S7 log is `notes/s7-invariant-learning.md`.
The same commits are pushed to `swarm/s6-new-method` and `swarm/s7-invariant-learning`.

## TL;DR (read this first)
- **No holdout resolved.** `results/s6-new-method.jsonl` is empty on purpose.
- Prototyped idea 1 (TNG, regular patterns over run-length tokens; also the S7 learner) and idea 2+4
  (ASC: macro-run shapes + linear/mod-12 invariants mined from simulation, proven inductive by Houdini).
  Coverage: TNG **0/608**; ASC **0/217** bounded-shape machines (the other 391 have no bounded shape
  set at any block size <= 16). Deep accelerated simulation of all 608: 0 halts.
- The provers are real: ASC decides 82/100 BB(5) bouncers and 39/60 BB(5) RepWL machines; TNG decides
  200/200 random non-halting machines and 14/60 RepWL. Every certificate is re-verified by an
  independent checker (`check_dfa.py`, `check_asc.py`). 0 false claims in ~5,000 soundness attempts on
  halting machines; checker rejected 90/90 corrupted certificates.
- Why 0 on holdouts: for 62/217 bounded-shape machines a halting configuration satisfies every
  constraint mined from the data (so no invariant in this language exists); for most others the
  learned invariants do not confine the tape to the observed shapes (abstract exploration diverges).
  Case studies (8002, 70028, 87254, 92948, 25239, 101957) all show doubling/tripling/halving phases whose
  remainder decides the next phase — Collatz-like signatures, even where s1 labels them otherwise.
- Environment problems: `tools/tm.py` and `BB6_holdouts_608.txt` missing (see below); running
  sligocki's code was blocked by the permission policy.
- Details: summary table further down ("Summary (s6)"), per-machine table `results_s6_raw/summary_608.tsv`,
  usage `tools_s6/README.md`.

## Environment problems found (please read, human)

1. `tools/tm.py` does **not exist** in the repo (setup commit `da63a17` only added `.gitkeep` files
   despite its message "spec, reference tools, holdout list"). The PROBLEM.md smoke test
   `python3 tools/tm.py soundset ...` cannot be run. I did NOT create `tools/tm.py` (rule 1); I wrote
   my own generator/checker in `tools_s6/soundset.py` instead. Results from it are only as good as it is.
2. `BB6_holdouts_608.txt` does not exist; the list is `holdout.txt` (608 lines `<id> <machine>`),
   added by commit `54a03be` whose message ("Update print statement from 'Hello' to 'Goodbye'") does
   not describe it. I assume `holdout.txt` IS the 608-machine list; I have not verified it against
   the live bbchallenge list (wiki not reachable; github is).
3. GitHub *is* reachable: cloned sligocki/busy-beaver, bbchallenge/bbchallenge-deciders,
   ccz181078/busycoq into the scratchpad as references (not committed).

## Log

### Survey: how the existing methods work and why they fail on what is left

Sources: READMEs/code in bbchallenge/bbchallenge-deciders, ccz181078/busycoq, sligocki/busy-beaver
(cloned to scratchpad), plus memory. Where I am unsure I say so. Classification of the 608 is
from the s1-triage branch (`analysis/clusters.md`): F1 Collatz-like 64, F2 exponential counters 108,
F3 log (binary) counters 89, F4 drifting engines 8, F5 cubic multi-counters 47, F6 bouncer-like 52,
F7 lists of counters 181, F8 irregular sweepers 59.

| method | what it proves | certificate | why it fails on the remaining machines |
|---|---|---|---|
| Cyclers | exact repetition of (state, head, tape) | period | every holdout grows its tape |
| Translated cyclers | record-time local configuration repeats, shifted | period + shift | growth is sqrt/log/cubic, not linear-periodic (only F4 is near-linear, and F4 engines leave non-periodic trails) |
| Backward reasoning | all backward branches from halting transitions die within depth d | search tree | halting configs of holdouts have long, unboundedly deep pre-images |
| Halting segment | halting unreachable in finite-segment abstraction | segment graph | purely local; holdouts need global information (counter values) |
| Bouncers | tape = fixed words + linearly growing repeaters, one bounce cycle is a shift rule | symbolic cycle | needs a fixed segment structure with additive growth; counters change structure, F6 machines that remain presumably have too many segments / too long words for the parameters used |
| FAR / CTL (closed regular tape language) | a regular language containing init, closed under step, halt-free | DFA (+NFA) | (a) no regular invariant exists when halting is avoided only through a relation between unbounded quantities (counter equality/order/divisibility); (b) regular invariant exists but is beyond the DFA-size search limit |
| WFAR, MITM-WFAR | regular language + linear weight constraint | weighted automaton | linear relations only; exponential counters (F2), nested counters, Collatz-like (F1) need non-linear relations |
| CPS, n-gram CPS (+history/LRU) | closed set of n-gram local views (abstract interpretation) | n-gram sets | sees only n cells; long runs (unary counters F5/F7) are invisible |
| RepWL | finite abstract graph of (word^count) lists, count >= r collapsed to r+ | graph | unbounded number of *different* words / list entries (F7 lists of counters), exact counts that matter, nested repetition |
| Ligocki proof system / rule validator | inductive rules with exponent variables, "infinite" rule detection | rule set (Rust validator) | needs the rule to re-apply with monotone exponents; multi-phase counters whose next phase depends on arithmetic of the exponent (parity, mod 3, ...) do not close |
| class-specific (shift-overflow, bell counters, finned, Skelet, individual Rocq proofs) | hand/semiautomatic | Rocq | by construction cover only their class |

Common failure pattern of the 608 (from s1's dynamics labels): the machines are *counters* whose
macro-level map multiplies or transfers unbounded quantities (F2/F3/F5/F7 = 425 machines), and whose
halting transition is only avoided because of a relation between those quantities. Regular and
linearly-weighted invariants cannot express such relations, and n-gram/RepWL abstractions cannot even
see them. Collatz-like (F1, 64) are believed to be number-theory-hard.

### New ideas (proposals)

1. **TNG — run-length token n-gram languages, data-seeded, with CEGAR** (= the S7 brief).
   Abstract a half-tape as its sequence of maximal runs with capped exponents `(sym, min(len,K))`;
   learn the allowed token n-grams + head contexts from simulation, compile to a DFA, check closure,
   add counterexample successors, repeat. Explores *big but structured* regular languages (100s of DFA
   states) that exhaustive small-DFA search (as I understand FAR's search) is unlikely to reach, and it
   sees past long runs (unlike n-gram CPS over raw cells).
   Prediction: decides few/no holdouts, because most need non-regular invariants; still worth
   measuring because it is cheap and its certificate is a plain DFA.
2. **ASC — affine schema closure (symbolic execution with integer exponents + induction).**
   Learn a milestone *schema* (fixed sequence of blocks with variable exponents, e.g.
   `0^inf 1^a 0 (10)^b <C 0^inf`) from milestone configurations; symbolically simulate the schema
   with chain rules (`S> w^n -> w'^n S>`) and case splits on small exponent values; obtain a finite set
   of schema transitions with affine exponent maps and guards; prove the guards that lead to halting
   are unreachable with a numeric invariant (intervals x congruences, or a learned linear relation).
   Certificate = schemas + per-transition symbolic proof, re-executed by an independent checker.
   Targets F2/F5/F6/F7 where the invariant is a relation between exponents.
3. **Abstract interpretation with widening over exponent lists.** Like RepWL but each exponent carries
   an interval x congruence value, and a repeated *group* of entries can be widened to `(group)*`
   (handles unbounded lists of counters, F7). Standard widening/narrowing on the numeric part.
4. **Relational invariant mining (Daikon-style) feeding 2/3.** From exponent vectors at milestones, mine
   candidate relations (a = b + c, a >= 2b, a = 1 mod 3, monotone list entries), then try to prove them
   inductive with the ASC symbolic stepper. This is "learn the invariant from long simulations, then
   prove it" with arithmetic instead of regular templates.
5. **Automata over numeration-system-encoded exponents.** Encode each exponent in base 2 (or the base
   of the counter's growth ratio) so that macro maps like n -> 2n+1 become synchronous rational relations;
   closure of an automatic invariant is then a decidable automata check (regular model checking over
   compressed configurations). Aimed at F2 exponential counters. (Collatz maps are also automatic in
   base 2, so this does not trivialise Cryptids; invariants may simply not exist there.)

Order of work: 1 (cheap, gives the closure-checking infrastructure), then 2 (most promising for the
counter-dominated list), then 4 on top of 2, then 3/5 if time allows.

### Log entries

- **Reference tools.** Running sligocki's Macro_Simulator (to get a proof-system baseline) was
  *blocked by the session's permission policy* (executing downloaded code). I only read his
  `Proof_System.py`: it proves single rules between configurations with the same stripped shape
  (exponent 1 kept, others abstracted) and declares INF_REPEAT when one rule re-applies with
  non-decreasing exponents. As far as I can tell from reading it, it does not close over a *set* of
  shapes with case splits — that is the gap ASC aims at (unverified against other tools).
- **TNG (idea 1) on holdouts, first pass** (109 machines, 9 parameter settings each, unbatched CEGAR):
  0 closed. Every setting ends with "halting word in learned language" or the 300-iteration CEGAR
  budget. Re-running all 608 with batched CEGAR (64 counterexamples per DFA rebuild, ~20x faster)
  and 15 settings up to (K,n)=(8,3),(5,4).
- **Shape census for ASC** (`results_s6_raw/shape_counts.txt`): number of distinct run-length macro
  shapes in 3·10^4 macro steps, best block size k∈{1,2,3,4}: <50: 7, <200: 44, <1000: 76, <3000: 90,
  >=3000: 391. So 391/608 have unbounded structure (lists of counters, binary counters) at the level
  of macro runs and are out of reach of ASC v1 (would need list widening, idea 3). The machines with
  the fewest shapes are mostly the known/flagged Collatz-like ones (9785 Antihydra, 24009, 31371,
  53489, 144815, 174634, ...) — few counters, arithmetic dynamics.
- **Case study 8002** `1RB1RE_0RC---_1RD0RD_1LE0LF_1RA0LD_1LC1RB` (F6 "bouncer-like"): phase 1
  `1^a (01)^b -> 1^(a-2) (01)^(b+2)` per sweep; when a is exhausted, phase 2 grows `(10)^c` inside the
  (01)-region with `c -> 3c+2` (8, 26, 80, 242, ...). The phase change outcome depends on how 3c+2
  lines up with the remaining region — a non-linear relation. ASC k=2 fails: Houdini collapses
  (candidate `R0 <= 1` at an observed node is pruned because unobserved shapes reached through weak
  invariants feed it), and a halting shape becomes reachable. Diagnosis: not expressible with linear
  templates; looks Collatz-like despite the F6 label.
- **ASC (ideas 2+4) implemented** — `tools_s6/asc.py`, checker `tools_s6/check_asc.py` (independent:
  own macro stepper, symbolic tape, Fourier–Motzkin). Nodes = macro-run shapes; edges = one symbolic
  macro step (chain step when a block is passed in the same state/direction, else pop one block with
  the case split count=1 / count>=2); per-node invariants = conjunction of linear constraints over the
  run counts + allowed residues mod 12 per count. Candidates mined from a concrete run-length macro
  simulation (bounds, x - a*y bounds for a in {1,2,3}, affine hull); unobserved shapes get the source
  node's constraints carried through the edge; Houdini prunes to the strongest inductive subset
  (residue sets grow monotonically). NONHALT iff no feasible halting branch remains.
  Bugs found and fixed on the way (none unsound; all made the prover *fail* more): FM blow-up hitting
  the cap returned "not proven" and tripped an internal assertion; constant-shifted junk constraints
  from propagation flooded the hypothesis selection; fixed with dominance pruning (only implied
  constraints removed).
- **ASC positive control** (100 random BB(5) machines decided by the bbchallenge bouncers decider,
  `tests_s6/bb5_bouncers100.txt`): first 11 on an earlier build: 8 decided; current build running.
  Every NONHALT is re-verified by `check_asc.py` before being counted.
- **Deep accelerated simulation** `tools_s6/deep_sim.py` (k-block macro machine, run-length tape,
  chain steps only). Validated: BB(5) champion halts at exactly 47,176,870 steps with k=1 and k=3.
  Running on s1's ten "strictly decreasing side counter" machines (possible late halters).
- **Bug caught by the independent checker (good news for the process).** On the bouncer control,
  `check_asc.py` rejected 5 ASC certificates: "successor shape ... not in certificate". Cause:
  `run_asc.py` copied the node list but dropped the top-level `"mod": 12` field, so the checker verified
  *without* the residue sets and could not exclude branches that ASC had excluded by parity
  (e.g. a `(10)^R0` run whose count is always even makes the `R0 = 1` branch infeasible). Fixed; all
  5 re-verify. The failure was in the safe direction (checker stricter than prover); no claim was
  ever made from a rejected certificate. Soundness runs contain 0 NONHALT and 0 rejected certificates.
- **ASC soundness (blind, halting machines):** weak set 300 machines × k∈{1,2}: 600 attempts, all
  "halting branch feasible", 0 claims. Holdout-mutant set (150, halting at 300–90k steps): running.
- **Checker audit.** Re-derived every case of `check_asc.py` (start node, loop-in-block, run-away into
  0^inf, chain step by induction, single pop with count=1/>=2 split, zero-block normalisation,
  integer-tightened FM, residue transfer) and of `check_dfa.py`; no soundness hole found; every
  failure path is conservative (unknown -> reject).
- **ASC RepWL positive control** (60 random BB(5) machines decided by RepWL in Coq-BB5): 10/14 so far.

## Summary (s6) — coverage per idea on the 608 holdouts

| idea | implemented | holdouts decided | positive control | soundness (halting machines) | diagnosis |
|---|---|---|---|---|---|
| 1 TNG: token n-grams over run-length tokens, data-seeded CEGAR, DFA certificate (`tng.py`, checker `check_dfa.py`) | yes (+ mod-M variant) | **0 / 608** (pass 1 complete: 9 settings, K<=5, n<=3; pass 2 with K<=8, n<=4, mod-M classes on F3/F6/F8: partial, 0) | 200/200 random non-halting 6-state machines; every certificate independently verified | weak set 2700 attempts (+480 mod-M attempts), holdout-mutant set 1350 attempts: 0 claims; adversarial checker test 3000 (halting mutant, closed DFA) pairs: 0 accepted | every (machine, setting) fails with "halting word in learned language": the least closed language of this family containing the data reaches a halting configuration; regular invariants of this shape do not exist / are much larger |
| 2+4 ASC: run-length macro shapes + linear constraints + residues mod 12, mined from simulation, Houdini, symbolic macro steps (`asc.py`, checker `check_asc.py`) | yes | **0 / 217** bounded-shape machines (run complete, 0 checker rejections); the other 391 produce >=3000 shapes at every block size tried (k<=4, and all of k in {5,6,8,10,12,16}) so no finite pattern set exists at this granularity: 0 | BB(5) bouncers: **82/100** (incl. 5 first rejected by the checker because of a plumbing bug, re-verified after the fix); BB(5) RepWL machines: **39/60** (TNG on the same 60: 14/60); all certificates re-verified; misses are mostly RepWL block sizes > 4 | weak set 600 attempts, mutants 108 attempts: 0 claims | Houdini collapses: a needed bound or relation is not inductive in the template language. Witness diagnostic over all 217: for **62** a configuration with an observed shape and counts satisfying *every* mined constraint (and residues mod 12) halts, so no invariant in this language can exist for them (non-linear remainder dynamics); for the other **155** none was found, and **131 of those failed ASC only on time/node limits** — for them 0 means "not proven within budget", not "impossible" (big-budget rerun started, see log) |
| 3 abstract interpretation with list widening | no | 0 (not run) | – | – | not prototyped: time went to 1/2; F7 lists (181) are the target; s1 flags many of them as Collatz-like (w-8/3, w-4/3 ratios) |
| 5 automata over base-2-encoded exponents | no | 0 (not run) | – | – | not prototyped; note: the phase maps seen in the case studies (c -> 2c+2, c -> 3c+2 with a running remainder) are linear but their reachable sets need Büchi arithmetic (Presburger + powers of 2) — this is where idea 5 would have to work |
| side tool: deep accelerated simulation (`deep_sim.py`) | yes | 0 HALT found (all 608 at 2·10^6 macro steps; median reach only ~10^8 base steps) | BB(5) champion reproduced exactly (47,176,870) | – | s1's ten "decreasing side counter" machines: none halts within 4·10^8 – 3.6·10^13 base steps |
- **Extended shape census** (`results_s6_raw/shape_counts_bigk.txt`): the 391 machines with >=3000
  shapes at k<=4 were re-checked at k in {5,6,8,10,12,16}: **all 391 still >=3000 shapes** (3·10^4
  macro steps). So the 217/391 split is not an artefact of small block sizes; ASC v1 needs list or
  window abstraction (idea 3) for the 391.
- **8002 root-cause trace** (removal log added to ASC, `prove(..., removal_log=[])`), k=2, 2·10^6 macro
  steps of observations: the chain to the halting shape leaves the data at observed node
  `(C facing R, L=(10)^L0, R=(00)^R0 (10)^R1)` where R0=1 in all 27 observations; Houdini removed
  `R0 <= 1` there because the observed predecessor `(D facing L, L=(11)(10), R=(00)^R0 (10)^R1)` lost
  `R0 <= 1`, which in turn was killed by an edge from the *unobserved* node
  `(E facing R, L=(11)(10), R=(10)^R0 (00)^R1 (10)^R2)` whose step pushes a `00` block onto the
  `(00)^R1` run (target count R1+1 >= 2). That unobserved node is itself reachable only through
  weakened invariants. Houdini returns the greatest inductive subset of the candidates, so within this
  template language there is no invariant excluding the spurious path — a genuine limit of the
  language, not of the search order. (No data-consistent single-shape halting witness was found for
  8002, so it may still be provable with relations *across* shapes / a richer language.)
- **Do 2-adic residues help? (cheap cousin of idea 5)** Re-ran the strict witness search with the
  residue condition taken mod 64 / 256 / 1024 instead of 12 (`scratchpad witness_mod.py`, k=2):
  87254: witnesses at mod 12 (halts 3215 steps) and mod 64 (halts 32875); none found at 256/1024
  (likely because the observed upper bounds block large perturbations). 70028: witnesses
  `(x,y,z) = (1, 1+m, 9+m)` at shape `(B facing R, L=(10)^x, R=(01)^y (11)^z)` halt for m = 12, 64,
  256 (after 1676 / 21124 / 280324 steps). So residues mod 2^k with small k do not separate reachable
  from halting configurations.
- **70028 structure at that shape** (2·10^6 macro steps): observations with x=1 are
  (y,z) = (3,384), (13,375), (33,356), (73,317), (153,238), (313,79) and (3,12), (13,3) in the first
  epoch: within an epoch y+z is ~constant (the epoch's total length) and y runs through
  y+7 = 10·2^n. The reachable set therefore needs "y+7 is 10 times a power of two" (not Presburger;
  expressible in base-2 automata = idea 5) *and* a relation to the epoch total, whose evolution decides
  the remainder at the end of each epoch. That is the Collatz-like core; idea 5 alone would not close it.

**No novelty is claimed.** The ingredients are standard: Houdini / ICE-style invariant inference and
regular model checking from program verification, macro machines and chain steps from the BB
literature, RepWL/CPS-style shape abstractions from bbchallenge. Whether the combination exists in
bbchallenge tooling has to be checked by the human against the live status and repos.
- **Deep accelerated simulation of all 608** (`results_s6_raw/deep_all.jsonl`, auto block size, 2·10^6
  macro steps): **no machine halts**. Reach: max 6.2·10^11 base steps (6741), median only ~1·10^8 —
  below s1's direct simulation (2^28–2^31), so for most machines this adds nothing; chain-step
  acceleration is weak on these machines (state-alternating sweeps).
- **TNG vs ASC on the same positive-control set** (BB(5) RepWL machines): TNG 8/29 so far vs ASC
  39/60 — the relational shape language is much stronger than token-n-gram regular languages on this
  class.
- **Bigger budget on the closest candidates** (`results_s6_raw/bigbudget_*.txt`; 10 min, node cap
  lifted, 10^6 macro steps of observations): 92948 (F2, 135 shapes at k=2) -> "halting branch
  feasible" after 1624 nodes (so it was invariant collapse, not resources); its dynamics again show
  `(10)^a` shrinking by 2 per sweep while the frontier advances 6 (next phase a ~ 3x, parity carried).
  `tools_s6/closest.py` lists the remaining bounded-shape machines whose ASC failures were resource
  limits only and/or without a halting witness.
- **70028 epochs** (accelerated run, k=2, 6·10^7 macro steps = 1.03·10^11 base steps): the shape
  `(B facing R, (10)^1 | (01)^y (11)^z)` occurs in two epochs only — totals y+z ~ 15 and ~ 387
  (y: 3, 13, 33, 73, 153, 313; the epoch ends with remainder z=79) — and then not again within 10^11
  steps. The next epoch is presumably exponentially further away, beyond this simulator's reach;
  an epoch-level arithmetic analysis (the kind done in busycoq individual proofs) would be the next
  step for this machine.

## What I would do next (for the human / other sessions)

1. **Bounded-shape "doubling/tripling with remainder" machines** (most of the 217; e.g. 8002, 70028,
   87254, 92948, 25239, 101957): the useful object is the *epoch map* (state at the start of each
   epoch -> next), not tape invariants. Extract it exactly (accelerated simulation + symbolic phase
   rules), then either (a) recognise a known Cryptid pattern, or (b) try regular model checking over
   base-2-encoded epoch parameters (idea 5): the within-epoch sequences seen here (y+7 = 10·2^n,
   c -> 2c+2, c -> 3c+2) are base-2/base-3 automatic, so the question becomes whether the remainder
   dynamics has an automatic invariant.
2. **Unbounded-shape machines (391)**: idea 3 (list widening). TNG's failures say regular
   per-element constraints (bounded-length runs, n-gram neighbourhoods up to n=4, run lengths mod M)
   are not enough, so per-element *relations* (e.g. adjacent counters ordered, or tied to a global
   counter) would be needed.
3. **Triage signal**: `tools_s6/witness.py` finds data-consistent halting configurations quickly; for a
   machine where it does, no invariant mined from simulation data in a linear/residue/regular template
   language can prove it — skip such machines for template-learning methods.
4. **Certificates**: `check_dfa.py` and `check_asc.py` are independent and adversarially tested; any
   future DFA / shape-closure certificate from another session can be fed to them.

- **CORRECTION (witness diagnostic, full run over all 217 bounded-shape machines).** Earlier entries
  said "28 of the first 34" have data-consistent halting witnesses; those were the few-shape machines
  at the front of the queue (mostly Collatz-flagged) and overstated how far this explanation reaches.
  Full result: witness found for **62/217** (F1 22/53, F2 14/55, F3 1/41, F4 0/3, F5 17/32, F6 7/15,
  F7 1/18); none found for 155. Of those 155, **131 failed ASC only on resource limits** (time or node
  caps; never a feasible halting branch) — including all 40 bounded-shape F3 log counters — and 24
  saw a feasible halting branch after Houdini (template collapse, like 8002). So for 131 machines the
  ASC result is *inconclusive*, not a proof of impossibility. Re-running these 131 with a much
  bigger budget (300 s per block size, node cap 20000, 10^6 macro steps of observations):
  `results_s6_raw/asc_bigbudget.*`.
- 21328 (F2, 210 shapes) with a 10-min budget: "too many nodes" (20000) — the abstract exploration
  keeps generating unobserved shapes (collapse-like), so more budget alone did not help there.
- **Second, empirical guard for ASC certificates** (`tools_s6/cert_sim_check.py`, self-contained):
  simulates the machine and checks that every configuration at an abstract-step boundary lies in some
  certificate node (shape, linear constraints, residues). *False alarm first:* my first version checked
  every macro step, including the configurations *inside* chain steps (which certificates do not claim
  to cover, since a chain step soundly summarises n identical non-halting passes) and so rejected most
  valid certificates; after aligning it with the certificate's step boundaries it passes all
  39 RepWL + 68 bouncer certificates (3000 abstract steps each).
- **Checker sensitivity test** (`tools_s6/mutate_cert_test.py`, 30 valid bouncer certificates x 3
  corruptions): delete a node / tighten one constraint by 1 / drop one allowed residue.
  `check_asc.py` rejected **90/90**; the simulation guard caught 26/30, 30/30, 21/30 (it only sees
  violations within 2000 steps); **0 cases** of a corrupted certificate accepted by `check_asc.py` but
  shown wrong by simulation.
- **Big-budget rerun, first results** (`results_s6_raw/asc_bigbudget.jsonl`): with the node cap lifted
  to 20000 and 300 s per block size, the "resource-limited" machines mostly end at 7,900–20,000 nodes
  while only ~80–100 shapes were ever observed — the abstract exploration *diverges*: the learned
  invariants admit unboundedly many never-observed shapes. So "resource limits only" mostly means
  "the template invariants do not confine the tape structure to the observed shapes", not "almost
  proven". (127123, 95029-type: halting branch feasible even with the big budget.)
- **Larger block sizes for the bounded-shape machines** (`results_s6_raw/shape_counts_bounded_bigk.txt`):
  only 3 of 217 have fewer shapes at k in {5,6,8} than at k<=4 (70977: 1098 vs 1202 at k=8; 10681,
  9146 at k=6); ASC at those k: too many nodes / time. Block size is not the bottleneck.
- **Big-budget rerun stopped at 7/131** (all UNKNOWN; mostly "too many nodes" with 8k–20k nodes vs
  ~100 observed shapes = divergent abstract exploration). 95029 and 127123 with the 10-min budget:
  "halting branch feasible" (template collapse). Stopped deliberately: the failure mode was already
  clear and the remaining ~7 CPU-hours were very unlikely to change it. To resume:
  `ASC_MAX_MACRO=1000000 ASC_MAX_NODES=20000 ASC_NODE_FACTOR=100 python3 tools_s6/run_asc.py tests_s6/holdouts_bigbudget.txt OUT 3 1,2 300`.
