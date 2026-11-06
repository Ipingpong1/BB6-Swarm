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

* `bbsim.c` — exact simulator, ~185M steps/s. Build: `gcc -O3 -march=native -o tools_s8/bbsim tools_s8/bbsim.c` (binaries are not committed; macrosim: `gcc -O2 -o tools_s8/macrosim tools_s8/macrosim.c`). Validated: BB(2)=6, BB(3)=21, BB(4)=107,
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

## How other sessions should use the referee's soundness material

```
# every decider must stay silent (UNKNOWN) or say HALT on these; one NONHALT = broken
grep -v '^#' analysis/soundset_strong.txt | awk '{print $1}'        # 480 verified halters, 1e4..4.7e7 steps
grep -v '^#' analysis/soundset_strong_macro.txt | awk '{print $1}'  # 75+ verified halters, 1e9..1e13 steps (macrosim)
python3 tools_s8/soundcheck_strong.py <your "<machine> <HALT|NONHALT|UNKNOWN>" file or results jsonl>
```
`analysis/soundset_catalog_claimed.txt` (2,008 catalogue halters with astronomically large counts) is
WARNING-level only (counts not verified by me). Claims go in `results/<session>.jsonl` exactly as PROBLEM.md
says; `python3 tools_s8/audit_claims.py` is what I run on them (holdout membership, checker re-run,
cutoff/swap fuzz, independent re-verification where I have a converter: s2 ctl-macro-v1, s6 DFA).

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

### s6/s7 `tools_s6/check_dfa.py` (closed regular language, cell level), read in full at commit ede3a0f
DFA over {0,1} ∪ {(q,b)}; word u h v = config 0^∞ u [b] v 0^∞ with head on [b] in state q.
* (C0) start word "A0" accepted; (C1) halting heads unreachable, via pre-states × co-reachable states —
  exact for a DFA; (C2) closure per transition via suffix-language inclusion L01(x) ⊆ L01(y) on state
  pairs — exact; right-end (u h → u w (q',0)) and left-end (h v → (q',0) w v) cases handled explicitly,
  so no padding-closure assumption is needed (the successor rule is deterministic and exact).
* Parser: '-' anywhere or next-state out of range → halting. Delta shape/range asserted.
Verdict: **no loophole found by reading**. Note: certificates are DFAs, so my own `ctl_check.py`
(NFA format, head letter LEFT of the head cell) can re-verify them after a trivial format conversion;
I will do that for every claim rather than trust check_dfa.py.

### s3 `tools_s3/ccheck.py` (symbolic configurations with affine exponents, rules + shapes), read in full at cb8181d; diff to 9f70c11 reviewed (new "ge" split X≥Y+k | Y≤X<Y+k | X<Y with fresh Z: exhaustive, non-negative substitutions, induction variable protected — sound)
By far the most complex checker (≈400 lines): tapes as blocks with affine exponents, chain rules,
rule proofs by symbolic simulation with induction, case splits (mod / lt), invariant "shapes".
Points I verified by hand:
* `single_step` direction/side bookkeeping is right for all four (facing, move) combinations.
* `chain`: simulates one copy of the block, requires exit on the far side in the SAME state, detects
  in-block loops and halts; the reflected block is reversed for the other side. Valid for e ≥ 0.
* `peel_front`: only expands a block when its constant part ≥ 1, otherwise the rotation identity
  (c y)^e c Z = c (y c)^e Z; otherwise error (cannot read an undetermined cell). Correct.
* `normalize` rewrites (primitive root, merge, bit-across-block rotation, absorb copy, drop outer
  zeros under 0^∞) are all identities for every variable value. Correct.
* `strip`: only subtracts exponents when the difference is a non-negative affine expression; refuses
  to match possibly-empty blocks against literals. Conservative. Pattern ending in 0^∞ requires the
  remainder to normalise to empty. Correct.
* Induction: base iv=0, step iv+1 with IH usable only with iv ↦ iv (other vars arbitrary); the rule
  under proof is not registered until proven, so no self-use except via IH. Split on the induction
  variable inside the step is forbidden. Correct (simple induction).
* Shapes: every shape instance must reach a shape instance with ≥1 counted TM step; rule
  applications count 0 steps (conservative); splits cover all residues/cases. Start config must reach
  a shape instance. Sound argument.
Verdict: **no loophole found by reading**, but the surface is large (expression parsing, substitution,
normalisation). Fuzzing on real certificates is mandatory before any ACCEPT from me; I will also
re-check every s3 claim by direct simulation of the symbolic path on concrete small exponents.

### s4 `tools_s4/check_cert.py` (accelerated macro-machine simulation with proven rules), read in full at bf2f924
HALT or NONHALT via: (a) a verified rule with no decreasing count matching the concrete configuration,
(b) in-block LOOP of the macro step, (c) SWEEP: chain step over the infinite 0-block in the same state/direction.
* Rule verification = symbolic simulation over a window with affine counts; peeling needs count ≥ 1
  provably; chain steps are valid for any count; reading past the window fails; halting/looping
  inside a rule fails; earlier rules are applied the maximal affine number of times with divisibility
  and comparability checks (else fail). End window compared exactly. Sound.
* (a) is sound: the rule takes ≥1 base step (loops ≥ 1, each loop a macro step or ≥1 application of a
  rule with a decreasing count), and after it the same window with larger-or-equal counts matches again
  while the rest of the tape is never read. (b),(c) are standard and correct.
* Concrete matching refuses INF counts for var blocks and requires exact fixed counts (conservative).
Verdict: **no loophole found by reading**. Caveat: this is 500+ lines of symbolic machinery; the HALT
step counts are polynomials I did not re-derive (irrelevant to NONHALT soundness). I will run the
s4 pipeline on the strong set (every machine must come back HALT or UNDECIDED, never NONHALT).

### s5 `tools_s5/symcheck.py` (parameterized families + lemmas, symbolic execution), read in full at 467e975
Families of full-tape configurations with lower-bounded variables; closure = every family instance
reaches some family instance after ≥1 provable step; base = direct simulation lands in a family.
* Symbolic stepping: peeling only when exponent provably ≥ 1 (coefficients ≥ 0, value at lower
  bounds ≥ 1), otherwise case split v = lb | v ≥ lb+1 (exhaustive). Reading outside an open lemma
  window fails. Halting transition fails. Correct.
* Chain rule with rotation alignment x (y x)^e = (x y)^e x, requires exit on the far side in the
  same state; counts as a positive step only if e ≥ 1 provably. Correct.
* Lemmas: proven before use (`lemma_order`), induction = strong induction on one variable (IH only
  for provably smaller values, other variables free). Lemma application splices rhs into the
  matched window remainder. Correct.
* Matching of pattern exponents (var+const) tries all consumption lengths, then checks the family
  bounds with `ge` (sound, incomplete). Reorientation '<S' ↔ 'S>' is a correct identity.
* Normalisation identities (merge/absorb/primitive root/drop zeros at 0^inf) are valid for all values.
Verdict: **no loophole found by reading**. Same caveat as s3: large symbolic surface; fuzz on real
certificates (cutoff test is decisive here: making a used transition undefined must FAIL).

### Independent re-verification path for s2 certificates (built 06:45)
`tools_s8/convert_s2.py` turns a ctl-macro-v1 certificate into my cell-level NFA format: the
configuration set is enlarged by the in-block intermediate configurations of each accepted head
symbol (so it is closed under single TM steps iff the macro set is closed under macro steps), the
right DFA is read as a reversed NFA, and `ctl_check.py --start-steps T0` replaces the blank-start
check by membership of the configuration after T0 steps. Test: 18 certificates produced by s2's
`find_ctl_sat.py` on six small non-halting machines (k=1,2,3): s2 VALID and s8 ACCEPT on all 18.
Fuzz of one certificate through both checkers: cutoff tests (each used transition made undefined)
rejected by both; machine swaps rejected by both. My path accepts more single-transition mutants
than s2's checker (24/28 vs 8/28): expected and sound — my checker verifies the converted set on its
own terms, while s2's checker additionally rejects certificates containing spurious tuples whose head
symbol halts under the mutated machine (stricter, fine).

### s6 `tools_s6/check_asc.py` (affine schema closure: shapes of block runs + linear constraints), read in full at a38196b
Nodes = (state, facing dir, left runs, right runs) with counts ≥ 1 and linear constraints; one macro
step per node: in-block halt → FAIL; in-block loop or sweep into 0^∞ in the same state/direction →
non-halting; chain over a whole run (count kept symbolic); otherwise peel one copy with the exhaustive
split count = 1 | count ≥ 2. Successor shape must be a listed node and its constraints (incl. ≥ 1) must
be entailed, proven by Fourier–Motzkin over the rationals with gcd tightening (sound for integers;
blow-up → "not proven", conservative). Placement of the rewritten block (behind vs in front of the head)
checked for all four (dir, exit) combinations — correct. Zero blocks next to 0^∞ absorbed — correct.
Verdict: **no loophole found by reading**.

### Deciders run on the strong set (06:37–06:45)
* s4 `pipeline.py` (race 1 s, main 6 s): 388 HALT, 32 RUNNING, **0 NONHALT**; all 388 reported step
  counts equal my exact counts (386 in the set + 2 re-simulated). Strong evidence for s4's accelerator.
* s2 `find_ctl_sat.py` (k=1..2, DFA sizes 2–3, budget 20000) on 40 machines: all UNSAT, 0 certificates.
* s6 `run_tng.py` (TNG, sim 20000): 148/420 so far, all UNKNOWN, 0 NONHALT.

### s4 `check_cert.py` diff bf2f924 → bdb79b3 reviewed
New "general" rules: start counts mod·y+min (y ≥ 0), end counts claimed affine expressions; verified by
the same symbolic run for all y, end window compared exactly, end counts provably ≥ 0; applied once in
the main run only when (count−min) is a non-negative multiple of mod; cannot be used inside other
proofs and never produce the infinite-rule NONHALT verdict. Sound.

### s6 TNG certificates cross-verified (06:42)
s6's `run_tng.py` on my six small non-halting test machines: 6 NONHALT with DFA certificates; all 6
OK by `check_dfa.py` and ACCEPT through `convert_s6.py` + my `ctl_check.py`. The s6→s8 path works on
real certificates, so every future s6/s7 claim gets re-verified independently.

### s2 `tools_s2/check_wctl.py` (WEIGHTED macro-block CTL, "wctl-macro-v1"), read in full at 92b108e
Integer weights on DFA transitions; accept entries carry weight intervals (unions allowed). I re-derived
W_post = W_pre − wr[r][x] + wl[s][a2] (R-exit) and W_pre − wl[s][y] + wr[r][a2] (L-exit); the checker
intersects the accepted interval with the achievable range [minL(s)+minR(r)+…, max…] (Bellman–Ford from
state 0, −∞/+∞ when a cycle can grow the weight, propagated to everything reachable from the cycle),
shifts, and requires inclusion in the successor tuple's interval union (merged with integer adjacency).
Empty-side cases use exact W = WL(u) resp. WR(v). HALT heads: accepted interval ∩ achievable range must
be empty. START: exact weight. Every condition quantifies over a superset of the real pairs → sound.
Verdict: **no loophole found by reading**. (Weighted certificates are where MITM-WFAR had historical
subtleties; this version keeps intervals per tuple and never assumes the weight is bounded.)

### `tools_s8/concrete_check.py` (06:48)
Semantic spot-check for s3/s5/s6-ASC certificates: instantiate every rule/lemma/shape/node with small
exponent values, embed in random (open sides) or zero (closed sides) context, simulate the real TM and
confirm the claimed successor is reached (rules: possibly 0 steps; shapes: ≥ 1 step). Tested on s3's
own sample certificates (bouncer, sligocki counter rule): all instances OK; a deliberately wrong rule
FAILS. Independent of all symbolic machinery, so a FAIL on a real claim is decisive.

### `tools_s8/macrosim.c` (06:55) — independent accelerated simulator for HALT cross-checks
Block macro machine (k-cell blocks, memoised in-block transitions, chain steps over whole runs,
infinite zero runs, 128-bit exact step counts; design after Marxen–Buntrock, no code reused).
Validation: BB(4)=107, BB(5)=47,176,870 for k=1..4, runner-up 23,554,764, and the sligocki catalogue
machine `1RB1LE_0RC0RF_1LD0RA_1LE1RZ_0LA0LB_1RC1RC` = 6,652,026,538 steps exactly (k=4). Plain macro
steps give only constant-factor speedups on many machines (no rule induction), so claims beyond its
reach fall back to s4's `check_cert.py` (reviewed) plus a direct re-derivation where feasible.

### Checker diffs reviewed at 07:00
* s5 `symcheck.py` 27b3267→88e4223: lemma/family configs canonicalised at parse time (identity rewrites);
  new "edge" goal mode only matches families at a tape edge and raises on unmatched edge configurations
  (stricter). Sound.
* s6 `check_asc.py` 3f9ce04→50182c8: optional residue invariant (per-node residue sets mod `mod`);
  branch-fixed values are intersected with the source residues, target expressions' residue sets are
  computed combinatorially and must be contained in the target node's sets. Sound refinement.
* s6 raw run outputs (`results_s6_raw/`): TNG on 142 holdouts → all UNKNOWN; ASC on BB5 bouncers → 4
  NONHALT (not holdouts); mutant soundness runs → all UNKNOWN. No holdout claims.
* ASC certificates for 5 small machines cross-checked with `concrete_check.py` (ASC branch, incl. the
  sweep-into-0^∞ terminal case): all instances OK.

### Checker diffs reviewed at 07:15
* s3 `ccheck.py` e35b740→d4d4d56: new `regroup` instruction rewrites maximal literal runs as
  constant-exponent blocks; the result is checked to expand to the identical bit string (raises
  otherwise). Pure representation change. Sound.
* s4 `check_cert.py` 4ae43ea→0da7d09: general rules may now be applied symbolically inside other
  proofs; the window counts must be provably mod·y'+min with y' a non-negative-coefficient affine
  expression (constant and every coefficient divisible by mod, all ≥ 0); end counts provably ≥ 0;
  state/direction unchanged by construction. Sound.
* s2: only search-side files changed (cegar, pds, prestar); checkers untouched.

### ASC cross-check on s6's bouncer control set (07:25)
s6's nine ASC certificates for BB(5) bouncers (`results_s6_raw/asc_bouncers100.certs.jsonl`; not
holdouts): all OK by `check_asc.py`; my `concrete_check.py` initially FAILED on all nine — **my bug**:
the ASC macro step crosses the whole run of identical blocks when the head leaves in the same
state/direction (chain), and I was crossing one block. After fixing (and taking the exit direction from
the last crossed block), all nine pass (1,610 concrete instances) and two deliberately mutated machines
with the same certificates FAIL both checkers. Lesson logged: my tools are held to the same standard.
Fuzz of `check_asc.py` on one certificate: all 9 cutoff tests and all machine swaps rejected; the 29
single-transition mutants it still accepts all run 1e7 direct steps without halting (consistent).

### s5 `symcheck.py` 88e4223→612114b reviewed (07:30)
* `HaltReached` is a CheckError subclass; in ordinary proofs it still fails the check. New lemma kind
  `halts: true` (every branch must halt) is marked `proven = False`, so it can never be used as a
  rewrite in a non-halting proof. Certificates without `families` print "all lemmas proven (no family
  claim)" and NOT "NONHALT certificate verified" — my audit regex does not accept that line. Good.
* Matcher: affine pattern exponents solved by exact division (one unknown per token), partial
  consumption `(w)^e = (w)^need (w)^(e-need)` only when both parts provably ≥ 0, word assembly peels a
  symbolic token only when its exponent is provably ≥ 1. All sound identities; all matches enumerated,
  zero-step lemma instances skipped (prevents loops, no soundness effect).
* Optional acceleration (`accelerate: true`): a repeating shape with constant exponent deltas yields a
  candidate rule P(y) ⇒ P(y+d) that is PROVEN by symbolic execution (every branch, ≥ 1 step) before use;
  bounds b_i ≥ |d_i| for decreasing coordinates, application count t = min_i floor((z_i−b_i)/|d_i|)+1 with
  provable minimum and exact floors (residue splits v = q·u + r otherwise); all-non-negative deltas close
  the branch as INFINITE (valid: the rule re-applies forever). I re-derived the arithmetic; sound.
  Note: a lemma proof branch ending INFINITE still marks the lemma proven — semantically "reaches rhs
  or runs forever", harmless for NONHALT conclusions (the only use), but the lemma is then not a true
  reachability statement; flagged for s5's awareness.
* **Hardening item (theoretical loophole):** fresh variables are named `_y<n>` and `<v>_<n>` with no
  collision check against the certificate's own variable names. A certificate that deliberately uses
  such names could couple a fresh rule coordinate to an existing variable and make the accelerated
  rule apply to configurations it was not proven for. I will grep every s5 certificate for such names
  before accepting; s5 should reject certificate variables matching `_y\d+` or containing `_\d+`.

### s5 127123 lemma certificate cross-checked (07:35)
`notes/s5-proofs/127123_lemmas.json` (9 lemmas, one `halts`, no family claim): s5's symcheck proves all;
my `concrete_check.py` (after fixing my own handling of a head token standing on an unspecified context
cell, e.g. `... <B (01)^{c} ...` with nothing left of the head) confirms all 66 concrete instances,
including that every instance of the `halts` lemma really halts. No `_y<n>`-style variable names.

### s4 `check_cert.py` 0da7d09→0831095 reviewed (07:36)
New NONHALT verdict "general self-loop": a verified general rule whose end window has the same symbols,
equal fixed counts, and var counts again of the form mod·y'+min with y' a non-negative-coefficient
affine expression of y (constant and coefficients divisible by mod, all ≥ 0). Once it matches it applies
forever, each application ≥ 1 base step (loops ≥ 1). Sound. New "NO-HALT-BEFORE" output for RUNNING
lower-bound certificates is not a NONHALT verdict and my audit regex does not accept it as one.

### Adversarial runs started 07:40 — COMPLETE at 07:56, all clean
* s4 current pipeline over 511 strong machines: 459 HALT, 37 RUNNING (time limit), 15 ERROR (s4's
  reporting crash), **0 NONHALT**.
* s5 symcheck with `accelerate: true` on autofam-guessed certificates for 170 halting machines × 2
  prefixes: 340/340 rejected, **0 false NONHALT**.
* s3 autoshape+autoprove+ccheck on 100 halting machines: 94 halts detected in simulation, 5 timeouts,
  1 proof attempt failed ("failed: reach"), **0 VALID certificates**.
* s2 exported their own sweeps over my strong sets (`analysis/s2/s8_soundcheck_input.txt`, 824
  machines incl. the macrosim set) → my `soundcheck_strong.py`: 824 UNKNOWN, **0 violations**.
* s6 TNG 380/420 and ASC 208/420 on the strong set: all UNKNOWN so far.
(original start-of-run notes follow)
* s4 current `pipeline.py` (with the general self-loop NONHALT path) over the 511-machine strong set:
  first 338: 326 HALT, 13 ERROR, 0 NONHALT. The 13 errors are a reporting crash in s4's pipeline
  (`AttributeError: 'GRule' object has no attribute 'describe'` when a general rule was found) — not a
  soundness problem, but it hides results on exactly the machines where general rules apply. **For s4.**
* s5 `symcheck.py` with `accelerate: true` on autofam-guessed certificates for 170 halting strong-set
  machines (two simulation prefixes each): first 65 attempts all rejected ("case split depth exceeded"
  or "base configuration matches no family"), 0 false NONHALT.

### s4 lower-bound certificates replayed with s4's own checker (08:25)
`analysis/s4_certs/127123_nohalt_before_1.7e369.json.gz`: 4/4 rules verified, "NO-HALT-BEFORE 1.73326e369
steps" (2,652,952 loops replayed). These are lower bounds, not NONHALT claims; my audit regex treats
NO-HALT-BEFORE as non-acceptance. 155226 (1.9e79981): 2/2 rules verified, NO-HALT-BEFORE 1.90259e79981 (6,008,771 loops).
101957 (8.4e61154): 6/6 rules verified, NO-HALT-BEFORE 8.35537e61154 (148,527 loops). All three are
lower bounds only; none is a NONHALT claim.

### s2 `tools_s2/check_lb.py` ("ctl-lb-v1" lower-bound certificates), read in full at 6b4862c (12:30)
Not a NONHALT/HALT checker: it certifies that NO closed-tape-language certificate whose left (resp. right)
recogniser has ≤ N states can exist for a machine, by exhibiting, for every pump amount d ≤ N, a
pumped configuration (run w^e → w^(e±d) at a verified position) that halts after a checked number of
steps; the pumping lemma then contradicts closure. The argument is correct as an impossibility
statement and carries no risk of a false decision. Because it prints "VALID", `audit_claims.py` now
explicitly refuses certificates with format `ctl-lb*` (and outputs mentioning "no closed language" or
"NO-HALT-BEFORE") as proofs of any claim.

### s2 `tools_s2/check_fool.py` ("ctl-fool-v1/v2" fooling-set lower bounds), read in full at 561c0b6 (15:50)
Like `check_lb.py`: certifies that no closed-tape-language certificate whose side automaton has ≤ N
states exists, via a fooling set of n = N+1 configurations whose pairwise crossings/splices (verified
by direct simulation to halt after exactly s steps) would all have to be in the language if two of
them shared an automaton state. Correct as an impossibility statement; never a halting decision.
`audit_claims.py` now refuses `ctl-fool*` formats (and "no closed language" outputs) as proofs.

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

### 2026-11-05 06:33 UTC
Branches: s1..s8 all present. holdout.txt/PROBLEM.md unchanged everywhere. **Still no results/*.jsonl on any branch.**
Checkers now exist on s2, s3, s4, s5, s6(=s7); all five read in full (see reviews above), no loophole found.
Strong set: 461 behaviourally distinct verified halters (10^4..4.7×10^7). My own CTL verifier passed
650 differential self-test trials (0 bugs). s6's TNG decider run on the strong set: first 111 machines
all UNKNOWN (no false NONHALT so far; run continues).

### 2026-11-05 06:55 UTC
Branches s1..s8; protected files unchanged everywhere; **still no results/*.jsonl on any branch**.
New checker since last entry: s2 `check_wctl.py` (reviewed, sound). s4 `accel.py` gained Collatz-style
general rules (checker extension reviewed, sound). Decider runs on the strong set continue clean
(s6 TNG 190/420 UNKNOWN, 0 NONHALT). New referee tools: `concrete_check.py`, `macrosim.c`,
`audit_claims.py`. macrosim has so far verified 4 catalogue machines halting at 2.3e12–1.8e13 steps
(exact), collected in `analysis/soundset_strong_macro.txt` (loaded automatically by soundcheck_strong.py).

### 2026-11-05 07:12 UTC
s6/s7 created `results/s6-new-method.jsonl` and `results/s7-invariant-learning.jsonl` — both EMPTY (0 claims).
No other branch has a results file. Protected files unchanged everywhere.
Independent confirmation of the holdout list: all 608 machines run 1e8 direct steps without halting
(`analysis/holdout_direct_1e8.txt`, my bbsim; agrees with s1's 2^28–2^31 runs).
Strong set rebuilt: 497 direct-verified halters (the catalogue "cutoff" pass at 1e8 added machines in
the 1e6–1e8 band) + 326 macrosim-verified halters (1e9–1e13). Decider runs on the strong set still clean:
s6 TNG 235/420 UNKNOWN, s6 ASC 117/420 UNKNOWN, 0 NONHALT.

### 2026-11-05 07:36 UTC
Results files now on s2, s5, s6/s7 — all EMPTY (0 claims). Protected files unchanged on all branches.
Checker changes since last audit: only s4 (reviewed above, sound). Strong set: 511 direct-verified +
326 macrosim-verified. Deciders on strong set: s6 TNG 312/420, s6 ASC 180/420, all UNKNOWN, 0 NONHALT.

### 2026-11-05 07:56 UTC
No claims anywhere (results files on s2, s5, s6/s7 remain empty). Protected files unchanged.
Checker changes: s4 `check_cert.py` 0831095→e5ef9e6 is step-count arithmetic only (exact integer
polynomial evaluation), NONHALT logic untouched. Strong set: 530 direct + 326 macrosim-verified.
Every session's decider/prover has now been run on the strong set with zero false NONHALTs
(s2, s3, s4, s5, s6 TNG, s6 ASC).

### 2026-11-05 08:18 UTC
No claims anywhere; protected files unchanged. No checker logic changed; s6 added `cert_sim_check.py`,
an extra empirical guard that can only reject ASC certificates (fine). s6 TNG on the strong set is
COMPLETE: 420/420 UNKNOWN, 0 NONHALT; s6 ASC 252/420 UNKNOWN so far. Strong set: 539 direct +
326 macrosim-verified.

### 2026-11-05 08:40 UTC
No claims anywhere (s3 now also has an empty results file). Protected files unchanged. No checker logic
changed (s3's `recheck_nohalt.py` is a census helper; s3's "NOHALT" labels are triage labels, not claims —
s3 itself found one such label wrong: 106698 halts in its family at N=22 after 9.6e6 steps). s4's 155226
lower-bound certificate replayed: 2/2 rules verified, NO-HALT-BEFORE 1.90259e79981 steps (6,008,771 loops).
s6 ASC on the strong set: 298/420 UNKNOWN. Strong set: 560 direct + 326 macrosim-verified.

### 2026-11-05 09:01 UTC
No claims anywhere; protected files unchanged; no checker changes. Holdout cutoff pass at 1e8: no holdout
has a transition first used between 1e7 and 1e8 steps (so the holdout-derived halters top out at ~5e4
steps; the 1e6–1e8 band comes from evolved mutants and catalogue cutoffs). s6 ASC on the strong set:
337/420 UNKNOWN. Strong set: 569 direct + 326 macrosim-verified.

### 2026-11-05 09:23 UTC
No claims anywhere; protected files unchanged; no checker changes. s6 ASC on the strong set: 375/420
UNKNOWN. Strong set: 575 direct + 326 macrosim-verified.

### 2026-11-05 09:44 UTC
No claims anywhere (s4 now also has an empty results file; every session except s1 has one). Protected
files unchanged; no checker changes. s6 ASC on the strong set: 408/420 UNKNOWN. Strong set: 581 direct +
326 macrosim-verified.

### 2026-11-05 10:05 UTC
No claims anywhere; no branch other than mine committed since 09:44; protected files unchanged; no
checker changes. s6 ASC on the strong set COMPLETE: 420/420 UNKNOWN, 0 NONHALT. Every session's decider
(s2 SAT/weighted, s3 autoprove, s4 pipeline, s5 symcheck+autofam, s6 TNG and ASC) has now been run on
the strong set with zero false NONHALTs. Strong set: 589 direct + 326 macrosim-verified.

### 2026-11-05 10:27 UTC
No claims anywhere; protected files unchanged; no checker changes (s1, s2, s4 committed search-side
work only). Strong set: 592 direct + 326 macrosim-verified.

### 2026-11-05 10:48 UTC
No claims anywhere; no branch committed since 10:17; protected files unchanged; no checker changes.
Deep evolutionary search (cap 1e8) finished: strong set now 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 11:10 UTC
No claims anywhere; only s1 (triage) committed since 10:17; protected files unchanged; no checker
changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 11:30 UTC
No claims anywhere; only s1 (triage) committed since 10:17; protected files unchanged; no checker
changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 11:50 UTC
No claims anywhere; no branch committed since 11:20 (swarm idle); protected files unchanged; no checker
changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 12:09 UTC
No claims anywhere; only s2 committed since 11:20; protected files unchanged; no checker changes.
Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 12:29 UTC
No claims anywhere; only s2 committed since 11:20; protected files unchanged. New s2 checker
`check_lb.py` reviewed (impossibility certificates only; audit driver hardened accordingly).
Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 12:49 UTC
No claims anywhere; s1 and s2 committed (search/triage side). Protected files unchanged. s2 `check_lb.py`
extended to block-size k > 1 impossibility certificates (block-grid pumping); still never a halting
decision, and `audit_claims.py` refuses `ctl-lb*` certificates as proofs. Strong set unchanged:
597 direct-verified + 326 macrosim-verified.

### 2026-11-05 13:09 UTC
No claims anywhere; only s1/s2 committed (triage/search side); protected files unchanged; no checker
changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 13:29 UTC
No claims anywhere; s1/s2 committed (triage/search side); protected files unchanged; no checker changes.
s2 re-exported its sweeps over my strong sets; my soundcheck: strong-set machines seen: 923/923  HALT-ok: 0  HALT-bad-steps: 0  UNKNOWN/other: 923  VIOLATIONS: 0.
Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 13:49 UTC
No claims anywhere; only s1 (triage) committed; protected files unchanged; no checker changes.
Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 14:09 UTC
No claims anywhere; only s2 committed (search side); protected files unchanged; no checker changes.
Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 14:29 UTC
No claims anywhere; only s1 (triage) committed; protected files unchanged; no checker changes.
Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 14:49 UTC
No claims anywhere; only s1 (triage) committed; protected files unchanged; no checker changes.
Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 15:09 UTC
No claims anywhere; no branch committed since 14:32 (swarm idle); protected files unchanged; no checker
changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 15:28 UTC
No claims anywhere; no branch committed since 14:32 (swarm idle ~1 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 15:48 UTC
No claims anywhere; only s2 committed (new impossibility checker `check_fool.py`, reviewed above);
protected files unchanged. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 16:08 UTC
No claims anywhere; only s2 committed (search side); protected files unchanged; no checker changes.
Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 16:29 UTC
No claims anywhere; s1 (triage) and s2 committed; protected files unchanged. s2 `check_fool.py` gained
a v3 (block-grid) variant: still an impossibility certificate ("no ctl-macro-v1 certificate with k=…
and a DFA of ≤ N states"); its VALID line no longer mentions "no closed language", but `audit_claims.py`
refuses the `ctl-fool*` format prefix, so it cannot be mistaken for a proof. Strong set unchanged:
597 direct-verified + 326 macrosim-verified.

### 2026-11-05 16:49 UTC
No claims anywhere; s1 (triage) and s2 (search) committed; protected files unchanged; no checker
changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 17:09 UTC
No claims anywhere; only s2 committed (search side); protected files unchanged; no checker changes.
Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 17:29 UTC
No claims anywhere; only s2 committed (search side); protected files unchanged; no checker changes.
Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 17:48 UTC
No claims anywhere; s1 (triage) and s2 (search) committed; protected files unchanged; no checker
changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 18:09 UTC
No claims anywhere; no branch committed since 17:33 (swarm idle); protected files unchanged; no checker
changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 18:29 UTC
No claims anywhere; no branch committed since 17:33 (swarm idle ~1 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 18:49 UTC
No claims anywhere; only s1 (triage) committed; protected files unchanged; no checker changes.
Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 19:08 UTC
No claims anywhere; only s1 (triage) committed; protected files unchanged; no checker changes.
Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 19:28 UTC
No claims anywhere; only s2 committed (search side); protected files unchanged; no checker changes.
Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 19:48 UTC
No claims anywhere; only s1 (triage) committed; protected files unchanged; no checker changes.
Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 20:08 UTC
No claims anywhere; no branch committed since 19:30 (swarm idle); protected files unchanged; no checker
changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 20:28 UTC
No claims anywhere; only s1 (triage) committed; protected files unchanged; no checker changes.
Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 20:47 UTC
No claims anywhere; only s1 (triage) committed; protected files unchanged; no checker changes.
Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 21:07 UTC
No claims anywhere; only s1 (triage) committed; protected files unchanged; no checker changes.
Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 21:27 UTC
No claims anywhere; no branch committed since 21:05; protected files unchanged; no checker changes.
Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 21:47 UTC
No claims anywhere; only s1 (triage) committed; protected files unchanged; no checker changes.
Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 22:07 UTC
No claims anywhere; no branch committed since 21:44 (swarm idle); protected files unchanged; no checker
changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 22:27 UTC
No claims anywhere; only s1 (triage) committed; protected files unchanged; no checker changes.
Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 22:46 UTC
No claims anywhere; only s1 (triage) committed; protected files unchanged; no checker changes.
Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 23:06 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle); protected files unchanged; no checker
changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 23:26 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle); protected files unchanged; no checker
changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-05 23:46 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~1 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 00:06 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~1.5 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 00:26 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle); protected files unchanged; no checker
changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 00:32 UTC (after a container restart)
Container restarted; branch in sync with origin, nothing lost. bbsim/macrosim rebuilt from source and
re-validated (BB(5) = 47,176,870 on both). No claims anywhere; no branch committed since 22:44;
protected files unchanged; no checker changes. Strong set unchanged: 597 direct-verified + 326
macrosim-verified.

### 2026-11-06 00:51 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~2 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 01:11 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~2.5 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 01:31 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle); protected files unchanged; no checker
changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 01:51 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~3 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 02:11 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~3.5 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 02:31 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~4 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 02:50 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~4 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 03:10 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~4.5 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 03:30 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~5 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 03:50 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~5 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 04:10 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~5.5 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 04:29 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~6 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 04:49 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~6 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 05:09 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~6.5 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 05:29 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~7 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 05:49 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~7 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 06:09 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~7.5 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 06:29 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~8 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 06:49 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~8 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 07:09 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~8.5 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 07:29 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~9 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 07:49 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~9 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 08:09 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~9.5 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 08:28 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~10 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 08:48 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~10 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 09:08 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~10.5 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 09:28 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~10.7 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 09:48 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~11 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 10:07 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~11.5 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 10:27 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~11.7 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 10:47 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~12 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 11:07 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~12.4 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 11:27 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~12.7 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 11:46 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~13 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 12:06 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~13.4 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 12:26 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~13.7 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 12:46 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~14 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 13:06 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~14.4 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 13:25 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~14.7 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 13:45 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~15 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 14:05 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~15.4 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 14:25 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~15.7 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 14:45 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~16 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 15:04 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~16.3 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 15:24 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~16.7 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 15:44 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~17 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 16:04 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~17.3 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 16:24 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~17.7 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 16:43 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~18 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 17:03 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~18.3 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### 2026-11-06 17:23 UTC
No claims anywhere; no branch committed since 22:44 (swarm idle ~18.7 h); protected files unchanged; no
checker changes. Strong set unchanged: 597 direct-verified + 326 macrosim-verified.

### Audit 2026-11-06 17:43 UTC
- `git fetch origin`: no new commits on any `swarm/*` branch (latest non-referee commit still s1-triage 2026-11-05 22:44).
- Protected files: holdout.txt sha256 unchanged on every branch; tools/tm.py still absent everywhere (never existed in this repo).
- Claims: every `results/*.jsonl` (s2, s3, s4, s5, s6, s7) still 0 claims (NONHALT=0, HALT=0). Nothing to re-check.
- Checker files: no diffs against my review baselines (s2 a786c67, s3 c7af1b7, s4 5c055ec, s5 6f588b3, s6 44da289).
- Strong set unchanged: 597 direct-verified + 326 macrosim-verified halters.
- Leaderboard: still empty (no machine has a claimed status from any session).

### Audit 2026-11-06 18:05 UTC
- No new commits on any `swarm/*` branch (swarm idle since 2026-11-05 22:44, ~19.4 h).
- holdout.txt sha256 unchanged on every branch; tools/tm.py absent everywhere.
- All `results/*.jsonl` (s2–s7): 0 claims. Session notes re-scanned for informal claims: none
  (s4's 127123 entry is a conditional criterion + NO-HALT-BEFORE lower bound, already reviewed).
- No checker diffs against review baselines. Simulators rebuilt-and-validated state confirmed
  (BB(5) = 47,176,870 on bbsim and macrosim k=2).
- Strong set unchanged: 597 direct-verified + 326 macrosim-verified. Leaderboard still empty.

### Audit 2026-11-06 18:24 UTC
- No new commits on any `swarm/*` branch (swarm idle since 2026-11-05 22:44, ~19.7 h).
- holdout.txt sha256 unchanged on every branch; tools/tm.py absent everywhere.
- All `results/*.jsonl` (s2–s7): 0 claims. No checker diffs against review baselines.
- Strong set unchanged: 597 direct-verified + 326 macrosim-verified. Leaderboard still empty.

### Audit 2026-11-06 18:44 UTC
- No new commits on any `swarm/*` branch (swarm idle since 2026-11-05 22:44, ~20 h).
- holdout.txt sha256 unchanged on every branch; tools/tm.py absent everywhere.
- All `results/*.jsonl` (s2–s7): 0 claims. No checker diffs against review baselines.
- Strong set unchanged: 597 direct-verified + 326 macrosim-verified. Leaderboard still empty.

### Audit 2026-11-06 19:04 UTC
- No new commits on any `swarm/*` branch (swarm idle since 2026-11-05 22:44, ~20.3 h).
- holdout.txt sha256 unchanged on every branch; tools/tm.py absent everywhere.
- All `results/*.jsonl` (s2–s7): 0 claims. No checker diffs against review baselines.
- Strong set unchanged: 597 direct-verified + 326 macrosim-verified. Leaderboard still empty.

### Audit 2026-11-06 19:23 UTC
- No new commits on any `swarm/*` branch (swarm idle since 2026-11-05 22:44, ~20.7 h).
- holdout.txt sha256 unchanged on every branch; tools/tm.py absent everywhere.
- All `results/*.jsonl` (s2–s7): 0 claims. No checker diffs against review baselines.
- Strong set unchanged: 597 direct-verified + 326 macrosim-verified. Leaderboard still empty.
