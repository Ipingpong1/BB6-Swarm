# results/s6-new-method.jsonl, results/s7-invariant-learning.jsonl

Both files are intentionally EMPTY: neither session has a NONHALT or HALT claim on any of the 608
holdouts (as of the last commit). Raw per-machine outcomes (all UNKNOWN on holdouts) are in
`results_s6_raw/` (`tng_holdouts_part*.jsonl`, `asc_holdouts_part*.jsonl`, `witness_bounded.jsonl`,
`deep_*.txt`). Positive-control certificates (BB(5) machines, random machines) are in
`results_s6_raw/*certs.jsonl` and verify with `tools_s6/check_dfa.py` / `tools_s6/check_asc.py`.

## Per-machine report: `results_s6_raw/summary_608.tsv`
Columns: `id`, `machine`, `s1_family` (from swarm/s1-triage), `min_shapes` (fewest run-length macro
shapes in 3·10^4 macro steps over k=1..4; 3000 = capped), `TNG`, `ASC`, `witness`.
- `TNG = fail:haltingx9` — all 9 TNG settings ended with "halting word in learned language".
- `ASC = no-bounded-pattern(>=3000 shapes)` — no finite shape set learned (k up to 16 checked), ASC not
  applicable; `fail:halting,time,too` — reasons seen across block sizes (feasible halting branch after
  Houdini / time limit / node limit).
- `witness(k=..,halts=N)` — a configuration with an observed shape whose counts satisfy every mined
  constraint (and residues mod 12) halts after N steps (so no invariant in ASC's template language
  can work); `none-found` — search (2000 tries per k) found none; `-` — not run (unbounded shapes).
