#!/bin/sh
# s1-triage pass 2: long early-start traces for transfer-rule machines -> macro-step fits.
# usage: tools_s1/pass2.sh <machines file "id machine"> <outdir> <nworkers>
set -e
IN=$1; OUT=$2; NW=${3:-4}
mkdir -p "$OUT"
i=0
while [ $i -lt "$NW" ]; do
  awk -v n="$NW" -v k="$i" 'NR % n == k' "$IN" > "$OUT/in$i.txt"
  ( tools_s1/trace "$OUT/in$i.txt" 32 40000 10 | python3 tools_s1/trace_analyze.py > "$OUT/sum$i.jsonl" ) &
  i=$((i+1))
done
wait
cat "$OUT"/sum*.jsonl > "$OUT/sum_all.jsonl"
python3 tools_s1/macro_fit.py "$OUT/sum_all.jsonl" > "$OUT/macro_fits.jsonl"
