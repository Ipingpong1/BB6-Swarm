#!/bin/bash
# run_ngram.sh <machine-list-file> <out-file> : learner+verifier over a list, k=3..6, T=20000
in=$1; out=$2; : > $out
while read -r line; do
  m=$(echo "$line" | awk '{for(i=1;i<=NF;i++) if($i ~ /^[01-][LR-][A-Z-]/){print $i; break}}')
  [ -z "$m" ] && continue
  res=UNKNOWN
  for k in 3 4 5 6; do
    python3 tools_s8/ngram_ctl.py "$m" 20000 $k > /tmp/ng_$$.json 2>/dev/null || continue
    if grep -q '"halted"' /tmp/ng_$$.json; then res="HALT(sim)"; break; fi
    v=$(python3 tools_s8/ctl_check.py -q --limit 300000 /tmp/ng_$$.json 2>/dev/null | tail -1 | awk '{print $1}')
    if [ "$v" = "ACCEPT" ]; then res="NONHALT k=$k"; break; fi
  done
  echo "$m $res" >> $out
done < <(grep -v '^#' "$in")
