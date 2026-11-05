# s3-counters notes

## SUMMARY (kept up to date)
- **Resolved holdouts: 0.** No NONHALT/HALT claims; `results/s3-counters.jsonl` is intentionally empty.
- Built a checkable-certificate pipeline for counter/bouncer-style non-halting proofs:
  `tools_s3/ccheck.py` (trusted, self-contained checker: symbolic configs with affine exponents, induction rules,
  residue/threshold/comparison case splits, closed shape sets) + `tools_s3/autoprove.py` (untrusted prover with
  loop acceleration) + independent concrete validator. Soundness evidence: checker negative tests pass;
  randomized differential tests of the step engine and normalizer (6000+ cases, 0 failures); 0/31 halting
  champions certified; 50/60 random sublinear dev machines certified with the final prover (46/60 earlier), all also validated by direct simulation.
- Holdouts: no certificate on the 80 fixed-shape holdouts (+F5/F6/F2/F3 families and census NOHALT machines tried).
  Analysis shows why:
  * **Overflow-type Cryptids** (closed-form macro maps per 2-adic class; halt iff a counter hits 2^k - c):
    101957 (c=1, verified N<=400), 144815 (c=1, N<=300), 31371 (c=3, N<=300), 53489 (sibling of 31371),
    55875 (c=4, N<=1000 + classes up to s=11). Orbits iterated 4e3..3e5 macro steps without halting ->
    "probviously non-halting"; deciding them is a number-theory question (Cryptid territory).
  * Collatz-like / chaotic maps with halting branches: 145615, 70028 family, 9146/10681, 25239, 126128, 17454
    (+104936, 47099; halting branch in the extended level space), 21328 (halting for random intermediate tails),
    and the 41 census HALTSET machines.
  * Census NOHALT (40 machines: no halting instance in their one-parameter families): all have digit-recursive
    maps (none shallow); listed in `analysis/s3-nohalt-candidates.md` / `analysis/s3-census.md`. Plausible but
    unproven; proofs need digit induction (shift-overflow style), beyond finite affine shapes.
- Census of all 608 holdouts: `analysis/s3-census.md` (522 NOFAMILY, 41 HALTSET, 40 NOHALT, 5 OVERFLOW).
- Classification table: `analysis/s3-counters-classification.md`; write-ups: `analysis/s3-101957.md`, `analysis/s3-31371.md`.

## Environment (2026-11-05)
- `tools/tm.py` and `BB6_holdouts_608.txt` are NOT in the repo; the holdout list is `holdout.txt` (608 lines `<id> <machine>`).
  Soundness smoke test via tm.py is therefore unavailable; I use my own soundness checks (see below).
- Running external code (sligocki/busy-beaver python) was blocked by the sandbox policy; I only *read* external code
  for reference (sligocki's rust validator design: rules proved by TM steps / chain rules / induction).
- s1-triage branch has a behavioural triage (`analysis/machines.tsv`, families F1..F8). I use it as a pointer only.

## Log
(Section headers originally carried guessed clock times; removed because they were inaccurate.)
### [phase] tools
- `tools_s3/tmsim.c` direct C simulator with snapshot events (validated: BB(5) champion halts at 47,176,870 steps).
- `tools_s3/rle.py`, `macro.py`, `events.py`: run-length display of tapes at edge events.
- `tools_s3/accel.py`: block-macro accelerated simulator (exploration only).
- `tools_s3/screen.py`: per machine, number of RLE tokens / distinct abstract shapes at edge events (2^21..2^22 steps).
  80 machines have <= 10 tokens and <= 12 shapes -> fixed-shape candidates for affine macro rules.

### [phase] checker + explorer
- `tools_s3/ccheck.py`: self-contained certificate checker. Symbolic configs with affine (nonneg-coefficient)
  exponents; proof instructions = TM steps, verified shift-chains, explicit rule applications, induction (IH with
  induction var fixed), residue / small-value case splits, closed set of shapes ("goal" must be reached with >= 1
  TM step on every branch). Tests: `tools_s3/tests/test_ccheck.py` (incl. halting machine, wrong goal, zero-step
  loop, bad IH must be rejected; sligocki's double-induction counter rule must be accepted). All pass.
- `tools_s3/symsim.py`: symbolic explorer (prover side).
- 145615 (`1RB0RE_1LC0RA_0LD1LB_1LA1LE_0LB0LF_1LD---`): macro analysis. With S'(k,b)=`0^inf (10)^k A> 1^b 0^inf`:
  S'(k,b+3)->S'(k+5,b) (proved symbolically by explorer), S'(k+1,0)->S'(7,2k+1), S'(k+1,2)->S'(22,2k).
  At b=0 decision points k evolves k -> 10*floor(k/3)+6 (k=0 mod 3) / +12 (k=2 mod 3); k=1 mod 3 enters a
  branch that leaves a permanent `(01)^7 1^5` tail (shape set not closed). Iterating the map from k=6 the
  k=1 (mod 3) case first occurs at round 12 (k=15978826, ~1e15 steps). Verdict: COLLATZ-LIKE (x10/3 with
  mod-3 branching) -> not provable by a finite affine shape set. Agrees with s1's label (5/3). Dropped.
- 10442: two-phase machine ((10)^a 1^b sweeps a+=2,b-=2; b=1: (a,1)->(3,2a+4); b=2: right-side sub-counter
  phase). Tractable but long; parked for the automatic prover.

### [phase] automatic prover + recurrence extraction
- `tools_s3/autoprove.py` (untrusted prover): symbolic simulation + loop acceleration (detects recurring tape
  structure with constant exponent deltas; proves 1-iteration rule R1 by simulation and n-fold rule R* by
  induction; applies R* with affine n after residue / threshold / comparison ("race") splits); closes branches
  by unification with a shape list. `autoshape.py` guesses shapes from edge events (lower bounds, parity,
  pairwise affine relations). `prove.py` / `batch.py` drivers; every certificate is re-verified by a separate
  `ccheck.py` process.
- ccheck gained the `ge` split (x>=y+k | x=y+j | y=x+z+1, z fresh); tests added (all pass).
- Validation: autoprove+ccheck produce a valid certificate for sligocki's test bouncer
  `1RB0RC_0LC---_1RD1RC_0LE1RA_1RD1LE` (rules 1^a A> 1^n -> 1^(a+2n) A>, shape 0^inf 1^a A> 0^inf).
- Batch over the 80 fixed-shape holdouts (first version): 0 certificates. Failure modes: 35 'reached halting
  transition' (shapes include unreachable halting configs, or genuine Collatz-like halting branch), 29 'op
  limit' (symbolic run degenerates into literal bits / nested loops not accelerated), 4 timeouts.
- `tools_s3/recur.py`: phase graph + exact affine transition fits from simulation.
- Machine notes (all heuristic):
  * 70028: 2-counter map with halving; (a,b) at `<E (10)^a 1^b` wanders irregularly -> chaotic/Collatz-like.
  * 126128: `(011)^a 0 1^b` sweeps a+1,b-2; resets add tails -> likely Collatz-like.
  * 25239: `1^(2a+3) 0 1^b` sweeps (a-1,b+6); reset map residue-dependent -> unclear, likely Collatz-like.
  * 48098: list of counters with carries (`<B 1^a 0 1^35 0 1^20`, a+2 per doubling); bell-counter-like. Needs
    nested induction; parked.
  * 9516: two-sided 2-counter machine; nested loops (inner 4-op cycle shifting a 00-defect through (01)^k).
  * 87254/95029 (siblings): conservative 1^a (01)^b transfer + complicated resets.

### [phase] 101957 -- Collatz-like reduction found (Cryptid territory)
Machine `1RB1LA_1LC0RE_1LF1LD_0RB0LA_1RC1RE_---0LD` (id 101957, s1: F2 multiplicative 2).
Macro configuration C(N) = `0^inf <D 1^N 0^inf` (head on the blank left of a solid block of N ones).
Measured by direct simulation from C(N) for every N in 3..100 (`m101957.c` in my scratch, to be committed as
tools_s3/m101957.c) and on the real trajectory: with t = number of trailing 1-bits of N and
N = 2^(t+1) m + 2^t - 1,
    C(N) -> C(g(N)),   g(N) = (2^(t+1)+3) m + 2^t + t - 1      (m >= 1)
    C(N) HALTS                                                  (m = 0, i.e. N = 2^k - 1; seen for 3,7,15,31,63)
    t=0: 5N/2;  t=1: (7N+1)/4;  t=2: (11N+7)/8;  t=3: (19N+27)/16;  t=4: (35N+83)/32.
Trajectory from blank: C(5) -> 9 -> 16 -> 40 -> 100 -> 250 -> 625 -> 1094 -> 2735 -> 2994 -> ... (all match g).
So: 101957 halts iff the orbit of 5 under g ever hits a number 2^k - 1. Each round multiplies N by
(1+3/2^(t+1)) with t ~ geometric, so hitting 2^k-1 has probability ~1/N per round (summable): "probviously
non-halting", but it is a Collatz-type question => CRYPTID TERRITORY, not provable by a finite affine invariant.
(Not formally certified yet: the map above is empirical for N<=100 plus the trajectory; a formal reduction would
need rules parameterized by t.)

### [phase] prover validation, soundness, triage tools
- Dev set 1 (60 random 6-state machines, no halt in 2M steps, width>=30; mostly translated cyclers):
  57/58 valid certificates (all rule-free).
- Dev set 2 (60 random machines with sublinear growth, width 30..3000 at 2M steps: bouncers / counters):
  **46/60 valid certificates** (several need acceleration rules: up to 20 proved rules), all re-verified by a
  separate ccheck.py process and all 46 pass the independent concrete validator (`concrete_validate.py`:
  rules checked by direct simulation on random instances, shape instances simulated directly).
- Soundness: 31 long-running *halting* champions from sligocki's Machines/ (6x2-*, 5x2-47176870 etc.;
  `1RZ` mapped to `---`): 0 certificates produced (31/31 FAIL), as required. Checker negative tests pass.
- New checker instruction `regroup` (literal runs -> constant-exponent blocks; checker re-verifies the bit string)
  so chains can cross long literal runs in O(1).
- Holdouts (80 fixed-shape candidates), 3rd run: 0 certificates. Main failure: loop bodies detected from two
  same-signature snapshots do not generalize (nested dynamics across scales, 2-counter races with extra
  literal growth), and genuinely Collatz-like halting branches.
- Triage tools: `sweep.py` (instantiate trajectory shapes on a parameter grid, simulate directly, record
  halting instances) -- too weak to separate Cryptids (Antihydra instances do not halt within budget);
  `fammap.py` / `onepar.py` (tabulate one-parameter macro maps N -> N' by exact simulation, fit affine maps
  per residue class) -- this is what cracked 101957.

### [phase] one-parameter macro maps over the 80 fixed-shape holdouts (`onepar_batch.py`)
For each holdout: the 4 most frequent 1-exponent edge shapes K, instances N=3..30, exact simulation to the next
1-exponent shape. Findings (empirical, N<=30 unless stated):
- **Digit-dependent ("shift-overflow-like") maps are the norm.** The successor value depends on trailing digits of N
  in base 2 or 3, with growth factors like 5/2, 7/4, 11/8 (101957), 4/3, 16/9 (30875), 8/3 (17454/104936/47099).
- Families WITH halting instances (halt for specific small N; Cryptid-like if the orbit can hit them):
  9516, 9785 (Antihydra: halts for all even N in `1^N 0 1 A>`), 12891, 13743, 15053, 16113, 20053, 21883,
  24009, 25239, 26350, 28830, 31371 & 53489 (halt at N=2^k-3 / 2^k-5, overflow-type), 35167, 35366, 48098,
  48709, 50923, 55875, 101957 (N=2^k-1).
- Families with NO halting instance found (and erratic digit-dependent maps): 8002, 10442, 9146 & 10681
  (9N/4+3 | 63N/8+7/8: mod-8 branching, Collatz-like), 17454 & 104936 (identical maps), 47099, 30875, 58362,
  65352, 65944, 70770, 76238, 78977, 95029, 96840, 103424, 107543, 119197, 126128, 141950, 145615, 160156, 162473.
  These are the only candidates where a *total* macro map (=> provable) is conceivable; all have digit
  recursion, i.e. the invariant needs shapes for the intermediate digit-processing stages.
- 8002: family `1^N E>`: N odd -> 2N+8; N even -> digit-dependent (24->332->1142->3340->12916->32612->108606).
- 30875: `<D 1 0 1^N 0 1 1`: N=1 mod 3 -> (4N-1)/3; N=0,3,2,5 mod 9 -> (16N-9)/9, (16N+15)/9, (16N+31)/9, (16N-17)/9;
  N=6,8 mod 9 deeper. But the real trajectory also grows extra right-hand blocks (`0 1^7`), so it is not a
  closed 1-parameter system.

### [phase] 17454 (and siblings 104936, 47099): digit-recursive counter, probably total, but stack grows
Machine 17454 `1RB---_0RC0RE_1RD1RF_1LE0LB_1RC0LD_1RC1RA` (s1: Collatz-like 4/3).
- Main dynamics confirmed on the real trajectory: A(M)=`0^inf 1^M A> 0^inf` -> X(M+1)=`0^inf 1^(M+1) 0 C> 0^inf` ->
  A(f(M+1)); trajectory 39 -> 107 -> 289 -> 2059 -> (predicted 39015).
- f (exact simulation, N=3..119): N=0 mod 3: 8N/3+1; N=1 mod 3: (8N+1)/3; N=2 mod 9: (64N-29)/9;
  N=5 mod 9: (64N-113)/9; N=8 mod 27: (512N-1315)/27; deeper residues follow base-3 digits (growth (8/3)^k).
  **No halting instance for N<=119**; N=26 -> 22037 (1.06e8 steps), 53 -> 17947 (7e7 steps); 98, 107 > 1.5e8 ops.
- Mechanism: phase 1 `1^(3j+k) <B 0 (01)^(4i) 1` moves 3 ones -> 4 (01)-pairs per round (x4/3), then x2 conversion;
  remainder 2 triggers another level on the result. The recursion keeps a stack of blocks on the tape
  (e.g. `1^6 0 1^62 ...`, `1 1 (10)^161 ...` at depth 2-3), so a finite set of affine shapes cannot close it;
  a proof needs shapes with repeated block lists ((1^b_i 0)*) plus counter constraints -- not supported by my
  checker. Verdict: plausibly NON-HALTING with a *total* digit-recursive map (NOT obviously Cryptid), but out of
  reach of the finite-shape method. Good target for a human / Rocq proof.
- Siblings with the same family maps: 104936 (identical map values), 47099 (same structure, different constants).
- 17454 update: N=98 -> 90743 (1.8e9 steps), 107 -> 14028; N=120..: all return so far (m17454.c). The recursion
  prefix is *merged*, not stacked forever: level-1 leaves `1^6 0 1^61 A>`, level 2 turns the prefix into
  `1 1 (10)^161 ...`. So a bounded set of shapes may exist after all; the autoprover now fails only in long
  concrete small-case branches. Retrying with a larger concrete-branch budget.
- 101957: iterating g from 5 for 30000 macro steps never hits 2^k-1 (N reaches 28099 bits) -- consistent with
  "probviously non-halting" (formula for t>=5 extrapolated from t<=4 + trajectory checks).
- 31371 (and sibling 53489): family `<A 1^N 0 1`: N even -> (3N+2)/2; N=3 mod 4 (N>=7) -> (5N+5)/4; N=1 mod 4
  depends on trailing zeros of M=N+3; HALTS exactly when N+3 is a power of two (N=5,13,29,61). Cryptid-like.
- 17454 correction: tracing the levels (`... 1^n 0 C>` events) shows a second counter in a left prefix
  (`1^6 0`, `1 1 (10)^3`, `1^3 0 1 0`, `1^3 0`, `1 0 1 0`, `1^10 0`, `(10)^4`, `(01)^4`, `1^12 0`) and the
  recursion continues even at n=162 (=0 mod 3). So the inner iteration is a 2-counter system; my 3-adic termination
  argument does not apply. Verdict downgraded to UNCLEAR / Collatz-like-until-proven.
- 17454 level dynamics (from `tools_s3/m17454L`-style traces and `tools_s3/m17454lvl.c` synthetic levels):
  level configs `0^inf 1^x (10)^y 1^n 0 C> 0^inf`, n' = (8n+c)/3:
    n=2 mod 3: x>=3 -> (x-3, y+2), c=-10;  x=2 -> (0, y+1), c=-10;  x=0 -> (2y+5, 1), c=-22
    n=0 mod 3: y>=2 -> (x, y-1), c=+9;  y=1 -> EXIT to A(M)
    n=1 mod 3: EXIT
  Whether the inner loop always exits is a Collatz-type random walk, BUT non-halting does not need exits; it
  only needs every branch to avoid the halting transition. Grid x<=6, y<=4, n=9..11: no halting at all.
  Complication: x=1 is reachable ((0,1)->(7,1)->(4,3)->(1,5)) and x=1 levels create prefixes outside the family
  (`1^6 0 1^4 0`, `1^6 0 1^6 0`, `(10)^3 1^3 0`): the prefix language grows (stack), so no finite affine shape
  set found. Status: UNCLEAR; promising for a human / richer-invariant proof (no halting branch seen anywhere).

### [phase] more overflow Cryptids, prover fix, halting search
- `tools_s3/overflow_fit.py`: tabulate a 1-parameter family map and fit it per 2-adic class of N+c when the
  halting set is {2^k - c}. Confirmed overflow-type: 101957 (c=1), 31371 (c=3), 55875 (c=4: halts at
  N=4,12,28,60 in `<E (10)^N 1`; classes N odd -> (3N+5)/2, s=1: 3u-4, s=2: 6u-1, s=3: 10u-3, no exceptions
  for N<=100). 9516, 12891, 13743, 15053 have irregular halting sets (general Collatz-like).
- 31371 closed form verified N=3..300 (`tools_s3/m31371.c`), trajectory matches, 1e5 macro steps without halting
  (write-up `analysis/s3-31371.md`).
- 101957 closed form verified N=3..400 (`analysis/s3-101957.md`).
- Randomized differential tests of the checker engine (`tools_s3/tests/test_engine_random.py`): 3230 random
  symbolic step/chain/regroup sequences vs direct simulation, 3000 normalize cases: 0 failures.
- Prover fix: loop generalization no longer turns constant, unchanged blocks into variables (this created
  unreachable configs such as `0^(x+2)` gaps that "reached halting" or exploded).
- Accelerated halting search (fastsim, 2e7 ops) on fixed-shape + F1 machines: reaches only 5e7..1e10 steps per
  machine (blocks do not compress), i.e. no better than s1's direct runs; stopped. No halts found.
- 17454: N=179 does not return within 3e11 steps (no halt either); level trace running.
- cfammap bug fixed: it only tried result exponents M <= 8N+64, so deep recursions were misreported as LIMIT
  (e.g. 21328 N=3 -> 307, N=11 -> 11323). Halting detection was unaffected (census verdicts stand; its 'limit'
  counts were inflated for runs before the fix).
- **21328** `1RB---_1LC0RB_0LD0LC_1RE1RB_1RD1LF_1LA0LE` (census NOHALT): family `0^inf 1^N B> 0^inf`:
  N even -> N+3; N=1 mod 4 -> (3N+17)/2; N=7 mod 8 -> (9N+85)/4; N=19 mod 32 -> (81N+1069)/16;
  N=27 mod 64 -> (243N+3263)/32; deeper residues further down (factor 3/2 per binary-digit level).
  N=3..200: 196 return, 0 halt, 43 and 123 still running (>3e9 steps). Trajectory 10,13,28,31,91,793,1198,...
  matches. Binary-digit recursion -> each N ends after finitely many levels; non-halting would follow if no
  branch ever halts (none seen). Mechanism has a variable tail (`1`, `1 1`, `0^3 1`, `0 0 1`) -> finite shape
  set not yet found. CANDIDATE (like 17454).
- Prover performance fix: no loop acceleration on fully concrete configurations (plain chains over regrouped
  constant blocks instead): C(20)->C(50) of 101957 went from 53 s / 986 auxiliary rules to 0.1 s / 0 rules.
  Failed accelerations are now caught (branch abandoned, signature blacklisted) instead of killing the proof.
- 101957 phase rule `0^inf <D 1^2m+4 0^inf -> 0^inf 1^m+2 B> 0 0 1^m+2 0^inf` (the halving phase) is now proved
  by the prover and verified by ccheck (rules-only). The full t=0 rule C(2m+4) -> C(5m+10) still times out.
- **16925** `1RB0RC_1RC---_1LD1RE_1LE0LD_1RA0LF_0RC0RB` (census NOHALT): family `<E 1^N 0 1`:
  N=2 mod 4: 3N/2+4; N=3 mod 4: (3N+1)/2; N=1 mod 16: (5N+23)/4; other classes deeper; N=3..120: all return,
  no halt. Same group as 17454/21328 (digit-recursive, no halting branch seen).
- 21328: distinct abstract shapes per macro step stay small in token count (<=13) but grow with recursion depth
  (N=11, a deep case of 3.8e7 steps, adds 30 new shapes). Running a shape-proof attempt with shapes collected from
  several N.
- 21328 structure: during a macro step the right end carries a small binary string that grows with recursion
  depth (`1`, `1 1`, `1 0 1`, `1 1 0 1`, `0 0 1 1`, `1 1 0 1 1`, `0^3 1 1`, ...) -- apparently a binary counter of the
  depth. The natural invariant is "affine counters + regular (binary) tail", i.e. a mixed affine/regular language;
  ccheck would need a regular-tail side token with DFA-based case analysis. Not implemented (multi-hour extension;
  could still fail if a specific tail pattern, e.g. an overflow, leads to halting).
- No modular obstruction for the overflow Cryptids: orbits of 101957 and 31371 (2e4 macro steps) hit every residue
  class mod m (m=3..39,45,63,81,105,127,255) that 2^k-c occupies.
- Prover: cache of proven n-fold loop rules (concrete C(20)->C(50) with acceleration: 53 s/986 rules -> 3.7 s/176).
- Feasibility test for an "affine + free regular tail" invariant on 21328: from synthetic configs
  `<C 0^a 1^3 (01)^b TAIL` with random a,b and random binary tails, 48/300 halt. The real dynamics keep tail and
  counters correlated, so a free regular tail would include halting configurations -> this extension would not
  suffice; dropped.
- 21328: the two long cases return: N=43 -> 983989 (2.9e11 steps), N=123 -> 136210 (5.6e9 steps). So for every
  N=3..200 the family `1^N B>` returns and none halts.
- cfammap: analytic pattern geometry pre-filter (first/last 1 must line up) -> no more quadratic edge matching.
- **17454 correction (important):** synthetic level configs with a two-block prefix `1^a 0 1^b 0 1^n 0 C>` (a,b<=12,
  n=9..14): 784 next-level, 228 exit, **2 HALT** (a=b=2, n=11 and n=14, both n=2 mod 3). Two-block prefixes are
  produced by the real level dynamics (x=1 levels give `1^6 0 1^4 0`), so 17454 has a genuine halting branch in its
  extended level state space; reaching it is a reachability question in a multi-counter residue-driven system ->
  CRYPTID/COLLATZ-LIKE, not a clean "total" candidate. (One-block prefixes 1^x (10)^y, x<=15, y<=8, n=9..14:
  864 configs, 0 halts.) Lesson: census NOHALT only means "no halting in 1-parameter families at small N".

### [phase] census complete
- `analysis/s3-census.md` / `.tsv`: one-parameter macro-family census of all 608 holdouts: 522 NOFAMILY (no
  one-parameter family seen >= 3 times: multi-counter/list machines), 41 NOHALT, 40 HALTSET, 5 OVERFLOW.
- OVERFLOW (overflow-type Cryptid candidates): 101957 (c=1), 144815 (c=1 in `1^N C>`), 53489 (c=2), 31371 (c=3),
  55875 (c=4/5 depending on family). New: **144815** `1RB0RF_1RC1RF_1LD0LE_---1LC_1RA1LE_1LC1RB`: N=2^(t+1)m+2^t-1 ->
  (2^(t+1)+1)m+2^t+t+1, halts iff N=2^k-1; trajectory matches; 3e5 macro steps without halting.
- Shallow-map screen of the 41 census-NOHALT machines (`tools_s3/shallow.py`): none has a map that is exactly affine
  on all residue classes at a small modulus; the best (82614, 92948, 101586, 105737) resolve all but ~2 classes by
  mod 16, the remaining classes need deeper binary digits. So no NOHALT machine is a finite-case-analysis target;
  all need digit induction.
- Census caveat found: 106698 was labelled NOHALT (5e6-step cap), but in its family `<C (010)^N 0 1` odd N -> N+3
  exactly while even N run long and **N=22 HALTS after 9.6e6 steps** -> HALTSET (Collatz-like). Re-checking all NOHALT
  machines' top family with a 1e8-step cap (N<=40), `tools_s3/recheck_nohalt.py`.
- 55875 higher classes computed directly (N = 2^s u - 4, u=3,5,7): s=8: 384u+5, s=9: 598u-3, s=10: 1536u+5,
  s=11: 2390u-3 (odd s follow a_s = (7*2^s+4)/6). Orbit from 6 iterated 4245 macro steps without halting (N reaches
  2401 bits) before needing s=13.
- Final prover run on the 80 fixed-shape holdouts (all fixes: history across splits, no concrete acceleration,
  failure catching, constant-block generalization, rule cache; 150 s each): 80/80 FAIL (mostly timeouts / op limits
  inside the digit-recursive phases; 6 'reached halting transition' = Collatz-like halting branches).

### Checker soundness checklist (for reviewers of `tools_s3/ccheck.py`)
- Every TM step (single or inside a chain) reads a *determined* cell; undefined transitions raise an error (no
  certificate can pass through a halting transition, including inside a chain's local simulation).
- Chains: the head must cross one copy of the block word from the facing edge and leave it on the far side in the
  same state; then w^e -> w'^e holds for all e by induction on e (local simulation only reads that copy).
- Rules: proved on their own LHS (open sides cannot be read beyond the given cells); induction = base n=0 and step
  n+1 using the rule itself only with n -> n (other variables arbitrary); applications use explicit substitutions
  with nonneg-coefficient expressions and exact prefix matching (`strip`) against the current tape.
- Case splits cover all valuations: mod (x = kx+r), lt (x = r | x+k), ge (x = y+k+z | x = y+j | y = x+z+1, z fresh);
  splitting the induction variable inside its own step is forbidden.
- Representation changes (normalize identities, peel/rotation `(cy)^e c = c(yc)^e`, regroup) are string identities;
  regroup re-verifies the bit string. Randomized differential tests: 0 failures (tests/test_engine_random.py).
- Non-halting argument: blank start reaches a shape instance; every shape instance reaches a shape instance after
  >= 1 TM step on every branch; hence infinitely many TM steps, never a halting transition.
- Note: no holdout certificate was produced, so this checker has only been exercised on dev machines and tests.
- `tools_s3/recurrences.py`: the overflow-type macro rules as code (101957, 144815, 31371, 55875) + exhaustive checker
  against exact simulation (`verify`: N=3..200 -> 198/198 agree for each, incl. halting cases) + orbit iteration
  (`orbit`: 1e5 macro steps without halting for 101957 / 144815 / 31371; 55875: 4245 steps, then needs class s=13).
- Soundness rerun with the final prover on the 31 halting champions: 31/31 FAIL (0 certificates).
- Final prover batch on the 20 census-NOHALT machines outside the 80 fixed-shape set: 20/20 FAIL (no certificate).
