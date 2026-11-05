#!/bin/bash
# usage: cmacro_batch.sh <list: id machine k off> <seconds> <out> <nproc>
LIST=$1; SECS=$2; OUT=$3; NP=${4:-4}
: > $OUT
cat $LIST | xargs -P $NP -L 1 bash -c 'r=$(echo $1 | ./cmacro $2 $3 30 '"$SECS"'); echo "$0 $2 $3 $r"' >> $OUT
