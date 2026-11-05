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
Nothing here proves anything; it is triage only. No HALT/NONHALT claims are made from it.
