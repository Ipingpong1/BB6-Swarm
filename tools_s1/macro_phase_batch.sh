#!/bin/sh
# s1-triage: macro-sim phase events + phase_configs, one machine at a time, keeping only the phase summary.
# usage: sh tools_s1/macro_phase_batch.sh <file of "id machine"> <log2 max steps> <out.jsonl> <tmpdir>
# Raw events (can be large) are deleted after each machine; MACROSIM_PHASE_MAXMB caps them (default here 16).
set -e
IN=$1; L=$2; OUT=$3; TMP=$4
mkdir -p "$TMP"
: > "$OUT"
while read -r id m; do
  [ -n "$id" ] || continue
  echo "$id $m" > "$TMP/one.txt"
  MACROSIM_PHASE="$TMP/ev.jsonl" MACROSIM_PHASE_MAXMB=${MACROSIM_PHASE_MAXMB:-16} tools_s1/macrosim5 auto "$TMP/one.txt" 20 "$L" > "$TMP/run.txt" 2>&1 || true
  python3 tools_s1/phase_configs.py analysis/clusters.json "$TMP/ev.jsonl" >> "$OUT" 2>> "$TMP/pc.err" || echo "{\"id\":\"$id\",\"error\":\"phase_configs failed\"}" >> "$OUT"
  rm -f "$TMP/ev.jsonl"
done < "$IN"
