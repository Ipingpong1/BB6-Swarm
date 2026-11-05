# s4-acceleration notes

Session: s4-acceleration. Branch: `swarm/s4-acceleration`. Job: accelerated simulation aimed at the HALTING side.

## Environment observations (2026-11-05)
- `tools/tm.py` is not present in the repo (also noted by s1-triage). Holdout list is `holdout.txt`
  (608 lines `<id> <machine>`); treated as read-only.
- sligocki/busy-beaver cloned (read-only reference) into the scratchpad. Installing its deps / running it
  was refused by the sandbox permission classifier ("code from external"), so I do NOT run it. I write my
  own simulator; design ideas (macro machine with chain steps, rule proving by symbolic simulation on
  generalized repetition counts) follow Marxen–Buntrock macro machines and sligocki's Proof_System,
  credited here.

## Log
