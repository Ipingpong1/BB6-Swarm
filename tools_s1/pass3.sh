#!/bin/sh
# s1-triage pass 3: integrate the long macrosim run (2^36, stats + snapshots) and the phase-level traces.
# usage: tools_s1/pass3.sh <scratch dir> <features_raw.json> [trace files for report.py ...]
#   <scratch>/m34/out*.txt   macrosim auto ... 34 (halting sweep to 2^34)
#   <scratch>/s36/out*.txt, snap*.jsonl   macrosim auto ... 36 with MACROSIM_STATS=1 MACROSIM_SNAP=...
#   <scratch>/rc/out*.jsonl, rare_?.jsonl  trace (anchor = halting state's defined transition) ... 36 200 0
#   <scratch>/ph/all_trace.jsonl  TRACE_SHAPECHANGE=1 trace ... 32 5000 22 on all 608 machines (F2, F5-F8, then F1/F3/F4 appended)
set -e
S=$1; FR=$2; shift 2
python3 tools_s1/long_growth.py analysis/clusters.json "$S"/m34/out*.txt "$S"/s36/out*.txt > analysis/long_runs.json
python3 tools_s1/late_stats.py "$S/s36" analysis
python3 tools_s1/snap_features.py "$S"/s36/snap*.jsonl > analysis/snapshots.jsonl
[ -s "$S/ph/all_phase.jsonl" ] || python3 tools_s1/phase_configs.py analysis/clusters.json "$S/ph/all_trace.jsonl" > "$S/ph/all_phase.jsonl"
cp "$S/ph/all_phase.jsonl" analysis/phase_level.jsonl
ls "$S"/rc/out*.jsonl >/dev/null 2>&1 && python3 tools_s1/rare_contexts.py "$S"/rc/out*.jsonl "$S"/rare_?.jsonl > analysis/rare_contexts_2e36.jsonl
python3 tools_s1/report.py "$FR" analysis holdout.txt 28 "$@" > "$S/report_out.txt"
python3 tools_s1/kmeans_check.py analysis/clusters.json 8 > analysis/kmeans_check.md
printf '\n\n## Structural-only variant\n\n' >> analysis/kmeans_check.md
python3 tools_s1/kmeans_check.py analysis/clusters.json 8 structural | tail -n +3 >> analysis/kmeans_check.md
tail -3 "$S/report_out.txt"
