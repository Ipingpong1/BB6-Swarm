#!/bin/sh
# s1-triage: per machine, compact macrosim phase events (MACROSIM_PHASE_COMPACT=1, up to 10^6 events) ->
# tools_s1/stage_scan.py summary line; the compact events are kept gzipped as <tmpdir>/ev_<id>.jsonl.gz. Optional env: MACROSIM_K,
# MACRO_TIMEOUT (seconds per machine; a killed run is scanned up to its last complete event, field `truncated`).
# usage: sh tools_s1/macro_stage_batch.sh <file of "id machine"> <log2 max steps> <out.jsonl> <tmpdir>
IN=$1; L=$2; OUT=$3; TMP=$4
mkdir -p "$TMP"
while read -r id m; do
  printf '%s %s\n' "$id" "$m" > "$TMP/one.txt"
  MACROSIM_PHASE="$TMP/ev.jsonl" MACROSIM_PHASE_COMPACT=1 MACROSIM_PHASE_MAXEV=${MACROSIM_PHASE_MAXEV:-1000000} MACROSIM_PHASE_MAXMB=${MACROSIM_PHASE_MAXMB:-256} \
    timeout "${MACRO_TIMEOUT:-0}" tools_s1/macrosim6 auto "$TMP/one.txt" 20 "$L" >> "$TMP/run.txt" 2>&1 || true
  python3 tools_s1/stage_scan.py "$TMP/ev.jsonl" >> "$OUT" 2>> "$TMP/scan.err" || echo "{\"id\":\"$id\",\"machine\":\"$m\",\"error\":\"stage_scan failed\"}" >> "$OUT"
  gzip -c "$TMP/ev.jsonl" > "$TMP/ev_$id.jsonl.gz"; rm -f "$TMP/ev.jsonl"
done < "$IN"
