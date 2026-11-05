# s7-invariant-learning — running log

This brief arrived in the same session as s6-new-method; see `notes/s6-new-method.md` for the
environment problems (missing `tools/tm.py`, holdout file name) and the shared code in `tools_s6/`.

## Plan (from the brief)
1. Build the closure checker FIRST; test it on machines known to halt (it must fail on all of them).
2. Collect configurations from long simulations; learn a pattern language (regex over tape blocks
   with exponents + state + head) covering all of them.
3. Try to prove the learned pattern closed under the step function and halt-free.
4. Report: learned / closure proven / failed and why.

## Log
