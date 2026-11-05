# results/s6-new-method.jsonl, results/s7-invariant-learning.jsonl

Both files are intentionally EMPTY: neither session has a NONHALT or HALT claim on any of the 608
holdouts (as of the last commit). Raw per-machine outcomes (all UNKNOWN on holdouts) are in
`results_s6_raw/` (`tng_holdouts_part*.jsonl`, `asc_holdouts_part*.jsonl`, `witness_bounded.jsonl`,
`deep_*.txt`). Positive-control certificates (BB(5) machines, random machines) are in
`results_s6_raw/*certs.jsonl` and verify with `tools_s6/check_dfa.py` / `tools_s6/check_asc.py`.
