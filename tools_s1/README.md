# tools_s1 — s1-triage simulator and clustering

- `sim.c`: fast direct simulator (C). `gcc -O3 -march=native -o sim sim.c`;
  `./sim <file of "id machine" lines> <log2 steps> [first_line last_line] > out.jsonl`.
  Emits per machine: width/ones/reversals/sweeps at power-of-two checkpoints, record (new-cell) times
  (log-sampled), side-run lengths of records, record bursts, transition usage counts, and run-length
  tape snapshots (at checkpoints and at the first new left/right record after each checkpoint; full
  run lists only for the last 4 checkpoints and the final tape).
- `analyze.py <out_dir> <jsonl...>`: features (growth exponent, side pattern, macro-compressed tapes,
  block statistics, canonical form, known-cryptid matching) -> `<out_dir>/features_raw.json`.
- `report.py <features_raw.json> <analysis_dir> holdout.txt <log2 steps>`: rule-based clustering ->
  `analysis/clusters.json`, `analysis/clusters.md` (hypotheses text from `analysis/cluster_hypotheses.json`).

Pipeline used for the committed analysis:
```
gcc -O3 -march=native -o tools_s1/sim3 tools_s1/sim.c
for i in 0 1 2 3; do awk "NR%4==$i" holdout.txt > in$i.txt; tools_s1/sim3 in$i.txt 28 > part$i.jsonl & done; wait
python3 tools_s1/analyze.py OUT part*.jsonl
python3 tools_s1/report.py OUT/features_raw.json analysis holdout.txt 28
```
Other tools (each file has a usage line in its header):
- `trace.c` + `trace_analyze.py`: sweep-end / anchor-event traces -> transfer rules, coarse/windowed ratios.
- `macro_fit.py`: per-residue affine macro-map fits. `near_halt.py`: visits to the halting state.
- `simfast.c`: lean direct simulator (halting check + widths), ~180M steps/s.
- `macrosim.c`: macro-machine simulator (k-cell blocks, run-length tape, chain steps). Modes `run`, `check`
  (compares against direct simulation; 0 mismatches on all 608 for k = 1-6, 8, 12) and `auto` (picks k).
  In `auto` mode, `MACROSIM_STATS=1` appends exact per-transition use counts and last-use times, and
  `MACROSIM_SNAP=<file>` writes a JSON tape snapshot at every even power of two from 2^`MACROSIM_SNAP_FROM`
  (both validated against direct simulation on 48 snapshots of 12 machines).
- `same_table.py`: exact same-table groups (identical tables up to renaming/mirror, different start state).
  `merge.c`: checks whether members of such a group reach a common configuration (exact; none did by 2^26).
- `phase_configs.py`: phase-level configurations / stage labels from `TRACE_SHAPECHANGE=1` traces.
- `long_growth.py`, `late_stats.py`, `snap_features.py`: turn macrosim output into `analysis/long_runs.json`,
  `transition_stats.jsonl` + `late_core_groups.json`, `snapshots.jsonl`.

Long runs (all 608 to 2^36, ~1.5-2 h on 4 cores):
```
gcc -O2 -o tools_s1/macrosim4 tools_s1/macrosim.c
for k in 0 1 2 3; do MACROSIM_STATS=1 MACROSIM_SNAP=s36/snap$k.jsonl MACROSIM_SNAP_FROM=30 \
  tools_s1/macrosim4 auto s36/in$k.txt 24 36 > s36/out$k.txt & done; wait
python3 tools_s1/long_growth.py analysis/clusters.json m34/out*.txt s36/out*.txt > analysis/long_runs.json
python3 tools_s1/late_stats.py s36 analysis
python3 tools_s1/snap_features.py s36/snap*.jsonl > analysis/snapshots.jsonl
```

Nothing here proves anything; it is triage only. No HALT/NONHALT claims are made from it.
- `sibling_consistency.py analysis > analysis/sibling_consistency.json` — label-noise estimate from same-table siblings (late-window transition-use fingerprint in reference labels; also run inside `report.py`, which writes the same file and the `label_checks` field / tags `family-differs-from-matched-sibling`, `multi-rule-sweeps`).
- `macrosim auto ... ` with `MACROSIM_PHASE=<file>` (optional `MACROSIM_PHASE_FROM`, `MACROSIM_PHASE_MAXEV`): phase events
  (sweep ends at the edge of the materialised tape, shape-change filtered like `trace.c TRACE_SHAPECHANGE=1`, same JSON)
  for `phase_configs.py`, at macro-sim speed (2^36 and beyond). Output without the env var is byte-identical to before.
  Calibration at 2^32 against direct traces: same class and ratio for 9785, 24009, 21328, 65944 (x3/2) and 25239
  (irregular); but exponents are quantised to k-cell blocks, so integer coordinate rules with odd offsets are lost
  (15252: clean -> irregular), and residue-dependent boundary blocks can flood the shape filter (166535: 16534 events).
  Use it for stage RATIOS (Collatz-like detection), not for clean-counter rule detection. Build: `gcc -O2 -o tools_s1/macrosim5 tools_s1/macrosim.c` (the batch scripts `macro_stage_batch.sh` use the same source built as `tools_s1/macrosim6`).
  `MACROSIM_K=<k>` forces the block size (instead of the auto choice); with the machine's natural block (e.g. k=2 for 175628,
  whose counters are 10^x / 11^y) the exponents are exact block counts. `MACROSIM_PHASE_MAXMB` caps the event output (default 64 MB).
- `macro_phase_batch.sh <id-machine list> <log2 steps> <out.jsonl> <tmpdir>` — per machine: macrosim phase events -> `phase_configs.py`
  summary line, raw events deleted (keeps disk use small). Used for `analysis/phase_macro.jsonl`.
- `MACROSIM_PHASE_COMPACT=1` (with `MACROSIM_PHASE`): same shape-change filtered events, but each is only
  `[steps, side, state, W cells, merged runs, "3 largest runs blk^cnt@index"]` (tiny, so 10^6 events / 2^40 are fine).
- `stage_scan.py <compact events[.gz]>` — stage growth WITHOUT shape keys: per block that is ever the largest run, visit maxima
  (or every count if it stays largest), plateau starts (>= 5% jumps), label of the last 8 ratios (collatz-ratio-p/q, clean-xK,
  additive, irregular, few-stages). Calibration at 2^34 on 22 machines: all 7 known x3/2 ones (9785, 24009, 21328, 65944, 38519,
  66128, 175628) -> collatz-ratio-3/2; none of the 14 others; 18397 (x4/3 at 2^40) is not yet converged at 2^34 (irregular);
  166535 floods (27402 events, 4 stages). Machines with only a coordinate rule (15252 x' = 2x + 14) read irregular.
  Offsets by residue are only meaningful when the block is the machine's natural period (`exact`).
- `macro_stage_batch.sh <id-machine list> <log2 steps> <out.jsonl> <tmpdir>` — per machine: compact events -> `stage_scan.py`,
  events kept gzipped as `<tmpdir>/ev_<id>.jsonl.gz` for re-analysis. Used for `analysis/stage_scan.jsonl`.
- `stage_map.py <events.jsonl> <block> [p/q]` — per-stage values x of the largest token with that block (a stage starts when the
  largest token switches to this block), x mod q and the offset of the next stage from (p/q) x; for checking WHAT a non-integer
  stage ratio depends on (`analysis/stage_maps/`). Observation over a finite window, not a proof.
