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
