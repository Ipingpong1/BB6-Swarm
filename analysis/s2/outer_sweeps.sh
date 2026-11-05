#!/bin/sh
# outer-run families (first runs from the far end, exact below c then mod p, x j-block window) on the
# holdouts, then the same on the 923 strong halters (soundness).
O=analysis/s2/sweeps
P=${PROCS:-1}
for spec in "outer1c4p6 1:6,1:10,2:3" "outer2c4p6 1:6,2:2" "outer1c2p2 1:8,2:4,3:2"; do
  set -- $spec
  python3 tools_s2/sweep_pds.py holdout.txt $O/Po_$1 $2 --family $1 --procs $P > $O/Po_$1.log 2>&1
done
for spec in "outer1c4p6 1:6,1:10,2:3" "outer2c4p6 1:6,2:2" "outer1c2p2 1:8,2:4,3:2"; do
  set -- $spec
  python3 tools_s2/sweep_pds.py analysis/s2/s8_strong_all923.txt $O/s8Po_$1 $2 --family $1 --procs $P > $O/s8Po_$1.log 2>&1
done
echo ALLDONE
