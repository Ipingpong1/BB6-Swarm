# s3-counters: macro recurrences of counter-like holdouts (provable vs Collatz-like)

All recurrences below were **derived from exact simulation** (tables of a macro family's successor over many
parameter values, plus checks against the real trajectory). They are evidence, not proofs. "Macro family" =
an edge-event configuration with one or two block exponents; notation as in `tools_s3/ccheck.py`
(`<X` head on the cell to the left, `X>` head on the cell to the right).

Verdict key:
- **CRYPTID-LIKE**: the macro map has halting branches whose reachability is an arithmetic (Collatz / overflow)
  question about the orbit; no finite invariant can exclude them without solving that question.
- **COLLATZ-LIKE**: branch choice by residues of a growing counter, chaotic; halting branches likely.
- **UNCLEAR / candidate**: no halting branch observed anywhere; the macro dynamics are a digit-recursive iteration
  (whose termination is itself Collatz-like); non-halting plausible but needs a richer invariant than finite
  affine shapes.
- **OVERFLOW type** (sub-class of CRYPTID-LIKE): one-parameter macro map whose successor is affine in u on each
  class s of the 2-adic valuation N + c = 2^s u, and which halts exactly when N + c is a power of two.

| id | machine | macro family / recurrence | verdict |
|---|---|---|---|
| 101957 | `1RB1LA_1LC0RE_1LF1LD_0RB0LA_1RC1RE_---0LD` | C(N)=`0^inf <D 1^N 0^inf`; t = #trailing 1-bits of N, N=2^(t+1)m+2^t-1: C(N) -> C((2^(t+1)+3)m+2^t+t-1) for m>=1; **halts iff N=2^k-1** (checked N=3..100: halts exactly at 3,7,15,31,63). Orbit 5,9,16,40,100,250,625,1094,2735,2994,... | CRYPTID-LIKE (overflow type; orbit iterated 30000 macro steps without hitting 2^k-1) |
| 31371 | `1RB1LA_0LC0RC_1LE1RD_1RE1RC_1LF0LA_---1LE` | C(N)=`<A 1^N 0 1`: N even -> (3N+2)/2; N odd, N+3=2^s u: u>=5 -> N'+3=((2^(s+1)+1)u+2s-1)/2 (u=3: +2); **halts iff N+3 = 2^s** (N=5,13,29,61,125,253); verified N=3..300; trajectory 4,7,10,16,25,30,46,70,... matches; 1e5 macro steps without halting (see `analysis/s3-31371.md`) | CRYPTID-LIKE (overflow type) |
| 53489 | `1RB0RB_1LC1RE_1LF0LD_1RA1LD_1RC1RB_---1LC` | C(N)=`0^inf 1^N B> 0^inf`; N+2=2^s u (u odd): N' = ((2^(s+1)+1)u + 2s-3)/2 (u=3, odd s: 13, 43, 154); **halts iff N+2 = 2^k** (6,14,...,254; verified N=3..300); trajectory 7,12,17,27,42,50,59,90,... matches; 1e5 macro steps without halting (`tools_s3/recurrences.py`) | CRYPTID-LIKE (overflow type; shifted sibling of 31371) |
| 55875 | `1RB0RF_0LC1RE_---1LD_1LE0LB_0RF0LD_1RD1RA` | C(N)=`0^inf <E (10)^N 1 0^inf`; s=v2(N+4), u=(N+4)/2^s: s=0: (3u-7)/2, s=1: 3u-4, s=2: 6u-1, s=3: 10u-3, s=4: 20u+3, s=5: 38u-3, s=6: 96u+2, s=7: 150u-3 (exact for N=3..1000, `tools_s3/cfammap.c`); **halts iff N+4 = 2^k** (N=4,12,...,508); trajectory 6,11,19,31,49,76,103,157,238,359 matches; s=8: 384u+5, s=9: 598u-3, s=10: 1536u+5, s=11: 2390u-3 (odd s: a_s=(7*2^s+4)/6); orbit iterated 4245 macro steps without halting (N reaches 2401 bits; then needs class s=13) | CRYPTID-LIKE (overflow type) |
| 144815 | `1RB0RF_1RC1RF_1LD0LE_---1LC_1RA1LE_1LC1RB` | C(N)=`0^inf 1^N C> 0^inf`; t = #trailing 1-bits, N=2^(t+1)m+2^t-1: N' = (2^(t+1)+1)m + 2^t+t+1 for m>=1 (m=1 exceptions: t=2 -> 25, t=4 -> 82, t=6 -> 301); **halts iff N = 2^k-1** (3,7,...,255; verified N=3..300); trajectory 5,9,14,23,29,39,46,71,80,122 matches; orbit iterated 3e5 macro steps without halting (N reaches 120383 bits) | CRYPTID-LIKE (overflow type, sibling structure of 101957) |
| 145615 | `1RB0RE_1LC0RA_0LD1LB_1LA1LE_0LB0LF_1LD---` | S'(k,b)=`0^inf (10)^k A> 1^b 0^inf`: (k,b+3)->(k+5,b); (k+1,0)->(7,2k+1); (k+1,2)->(22,2k); at b=0 points k -> 10 floor(k/3)+6 / +12; k=1 mod 3 (first at round 12, k=15978826) enters a branch that leaves a permanent tail | COLLATZ-LIKE (x10/3, mod-3 branching, shape set not closed) |
| 70028, 113619, 35167 | `1RB1RD_0LC1RA_??_1RA1LE_1RF0LD_---0RE` family | 2-counter map with halving: from `<E (10)^a 1^b` either (2a+2, b-2a-4) or (a-b/2+2, 2b-3) depending on a race; (a,b) wanders irregularly | COLLATZ-LIKE / chaotic |
| 9146, 10681 | `1RB0LF_1LC0RB_0LD1LA_0RA1LE_0LA0RA_1LA---`, `1RB0LA_0RC1RD_0LD1RE_1LA0RF_0RD0LD_1RD---` | one-parameter maps 9N/4+3 (even) / 63N/8+7/8 (odd) and similar | COLLATZ-LIKE (mod-8 branching) |
| 8002 | `1RB1RE_0RC---_1RD0RD_1LE0LF_1RA0LD_1LC1RB` | `1^a (01)^b D>` sweeps (a-2,b+2); `1^N E>`: N odd -> 2N+8, N even -> digit-dependent (24->332->1142->3340->12916->...) | COLLATZ-LIKE (digit-dependent), no halting seen |
| 30875 | `1RB0LE_1LC0RD_0RA1LD_0LC1RA_1LF1LA_---1LA` | `<D 1 0 1^N 0 1 1`: base-3 digit map (N=1 mod 3: (4N-1)/3; mod 9 classes: (16N+c)/9; deeper for 6,8 mod 9); trajectory also grows extra right blocks | COLLATZ-LIKE / list-of-counters, no halting seen |
| 17454 (+104936, 47099 analogous) | `1RB---_0RC0RE_1RD1RF_1LE0LB_1RC0LD_1RC1RA` | A(M)=`1^M A>` -> X(M+1)=`1^(M+1) 0 C>` -> A(f(M+1)); f(N)=8N/3+1 (N=0 mod 3), (8N+1)/3 (N=1 mod 3); for N=2 mod 3 an inner iteration over levels `P_j 1^(n_j) 0 C>` with n_(j+1) ~ 8n_j/3 and a *prefix* P_j that is itself a slowly growing counter (`1^6 0`, `1 1 (10)^3`, `1^3 0 1 0`, `1^3 0`, `1 0 1 0`, `1^10 0`, `(10)^4`, `(01)^4`, `1^12 0`, ...); exit depends on (prefix, n mod 3). E.g. N=26: n=62,162,435,1163,3098,8254 -> 22037. Trajectory 39->107->289->2059->(39015). **No halting for N=3..200** (179 still running at >2e10 steps) | COLLATZ-LIKE: 2-counter inner iteration (prefix counter x main counter) with residue-driven exits; synthetic two-block-prefix levels (`1^2 0 1^2 0`, n=2 mod 3) HALT, so a halting branch exists in the extended state space |
| 9785 | Antihydra | (known) | CRYPTID (known) |
| 24009, 166535 | mxdys / racheline Cryptids | (known) | CRYPTID (known) |
| 10442 | `1RB0RF_1LC0RA_1LD1LB_0LE---_1LA0LA_1RE1LD` | `(10)^a 1^b` sweeps a+2,b-2; b=1: (a,1)->(3,2a+4); b=2: right-side sub-counter; 1-param family map erratic (3->10,4->20,5->40,6->54,7->42,...) | unclear (multi-phase), no halting seen |
| 25239 | `1RB1LE_1LB1LC_1RD0LE_---0RB_1RF1LA_0RA0RD` | `<A 1^(2a+3) 0 1^b` sweeps (a-1, b+6); residue-dependent resets; 1-param families halt at specific N | COLLATZ-LIKE |
| 126128 | `1RB1LC_1LC0RF_0LF1LD_0LE---_1RF1LC_1LE0RA` | `(011)^a 0 1^b` sweeps a+1, b-2; resets grow tails | COLLATZ-LIKE (list growth) |
| 48098 | `1RB0RA_0RC0LD_1LA1RF_1LE1LD_1LB1RE_---1RA` | `<B 1^a 0 1^35 0 1^20`, a+2 per doubling of time; list of counters with carries (bell-counter-like) | needs nested induction; unclear |

One-parameter families with halting instances (N<=30, from `tools_s3/onepar_batch.py`), i.e. machines whose
macro maps contain halting branches: 9516, 9785, 12891, 13743, 15053, 16113, 20053, 21883, 24009, 25239,
26350, 28830, 31371, 53489, 35167, 35366, 48098, 48709, 50923, 55875, 101957.

## Candidates with NO halting branch observed in their one-parameter families (digit-recursive macro maps)
(17454 and 21328 were later shown to have halting branches in their *extended* intermediate state spaces; whether those are reachable is again a Collatz-type question.)
These are the only fixed-shape/counter holdouts where a *total* macro map (hence non-halting) is plausible. In all
of them the successor of a one-parameter family depends on the base-2 or base-3 digits of N (a recursion over
digits), so a proof needs an invariant that captures the intermediate recursion stages (a growing prefix /
stack in 17454 and 21328) — beyond finite sets of affine shapes. Data from `tools_s3/cfammap.c` (exact simulation).

| id | machine | family | observations |
|---|---|---|---|
| 17454 | `1RB---_0RC0RE_1RD1RF_1LE0LB_1RC0LD_1RC1RA` | `1^N 0 C>` -> `1^M A>` | **DEMOTED: synthetic two-block-prefix level configs halt (see notes)**; N=3..200: all return (179: >3e11 steps, inner loop of 8+ levels); level system on prefixes 1^x (10)^y, see notes |
| 104936, 47099 | `1RB0LC_1RC1RE_1LA0LD_0RB0RA_1RB1RF_1RD---`, `1RB0LD_0RC1RA_1RD1RE_1LA0LE_0RA0RF_1RC---` | analogous to 17454 | same family-map values as 17454 (104936) / same structure (47099) |
| 21328 | `1RB---_1LC0RB_0LD0LC_1RE1RB_1RD1LF_1LA0LE` | `1^N B>` | N even: N+3; 1 mod 4: (3N+17)/2; 7 mod 8: (9N+85)/4; 19 mod 32: (81N+1069)/16; 27 mod 64: (243N+3263)/32; ...; N=3..200: no halt (43, 123 long) |
| 16925 | `1RB0RC_1RC---_1LD1RE_1LE0LD_1RA0LF_0RC0RB` | `<E 1^N 0 1` | 2 mod 4: 3N/2+4; 3 mod 4: (3N+1)/2; 1 mod 16: (5N+23)/4; other classes deeper; N=3..120: all return |
| 8002 | `1RB1RE_0RC---_1RD0RD_1LE0LF_1RA0LD_1LC1RB` | `1^N E>` | odd N: 2N+8; even N: digit-dependent; no halting seen |
| 10442 | `1RB0RF_1LC0RA_1LD1LB_0LE---_1LA0LA_1RE1LD` | `1 (01)^N 1010 A>` | erratic, no halting seen (slice of a multi-parameter system) |
