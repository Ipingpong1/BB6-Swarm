# s2-regular-languages notes

Session: s2-regular-languages. Branch: `swarm/s2-regular-languages`.
Job: closed-tape-language (CTL / FAR-family) certificates, pushed beyond existing deciders.

## Environment observations (2026-11-05)
- `tools/tm.py` and `BB6_holdouts_608.txt` are not present on any branch (S1 noted the same).
  The holdout list is `holdout.txt` (`<id> <machine>`, 608 lines). Treated as read-only.
  Consequence: the `soundset`/`soundcheck` smoke test from PROBLEM.md is unavailable; I write my own
  random-halting-machine generator for soundness testing (tools_s2/soundness.py) and log it here.
- 4 cores, 15 GB RAM. pysat (CaDiCaL 1.9.5 / Glucose) installed via pip.

## Log
