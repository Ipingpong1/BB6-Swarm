# s6-new-method — running log

Session also received the **s7-invariant-learning** brief mid-turn (same session). Because S7's
approach (learn a pattern invariant from simulation, then prove closure) is one of S6's own example
ideas, this session does both. Code lives in `tools_s6/`; the S7 log is `notes/s7-invariant-learning.md`.
The same commits are pushed to `swarm/s6-new-method` and `swarm/s7-invariant-learning`.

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
