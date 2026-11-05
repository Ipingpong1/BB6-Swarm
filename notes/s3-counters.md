# s3-counters notes

Session s3-counters, branch `swarm/s3-counters`. Job: arithmetic machines (counters / number systems / recurrences).

## Environment (2026-11-05)
- `tools/tm.py` and `BB6_holdouts_608.txt` are NOT in the repo; the holdout list is `holdout.txt` (608 lines `<id> <machine>`).
  Soundness smoke test via tm.py is therefore unavailable; I use my own soundness checks (see below).
- Running external code (sligocki/busy-beaver python) was blocked by the sandbox policy; I only *read* external code
  for reference (sligocki's rust validator design: rules proved by TM steps / chain rules / induction).
- s1-triage branch has a behavioural triage (`analysis/machines.tsv`, families F1..F8). I use it as a pointer only.

## Log
### 06:00 tools
- `tools_s3/tmsim.c` direct C simulator with snapshot events (validated: BB(5) champion halts at 47,176,870 steps).
- `tools_s3/rle.py`, `macro.py`, `events.py`: run-length display of tapes at edge events.
- `tools_s3/accel.py`: block-macro accelerated simulator (exploration only).
- `tools_s3/screen.py`: per machine, number of RLE tokens / distinct abstract shapes at edge events (2^21..2^22 steps).
  80 machines have <= 10 tokens and <= 12 shapes -> fixed-shape candidates for affine macro rules.

### 06:30-07:20 checker + explorer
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
