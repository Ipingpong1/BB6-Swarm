# s1-triage notes

Session: s1-triage. Branch: `swarm/s1-triage`. Job: behavioural triage + clustering of all 608 holdouts.

## Environment observations (2026-11-05)
- `tools/tm.py` is **not present** in the repo (neither on master nor this branch). PROBLEM.md refers to it
  for `soundset`/`soundcheck`; that smoke test is therefore unavailable to this session for now.
- The holdout list is committed as `holdout.txt` (608 lines, format `<id> <machine>`), not
  `BB6_holdouts_608.txt` as PROBLEM.md says. I treat `holdout.txt` as the holdout list and never edit it.
  The first column looks like a bbchallenge-style index (e.g. Antihydra appears as `9785`).
- Antihydra (`1RB1RA_0LC1LE_1LD1LC_1LA0LB_1LF1RE_---0RA`) is in the list (line 36, id 9785). Known Cryptid.
- Network: wiki.bbchallenge.org and bbchallenge.org blocked (403 at proxy); raw.githubusercontent.com reachable.
- 608 machines, 610 `---` entries => 2 machines have two undefined transitions.

## Log
