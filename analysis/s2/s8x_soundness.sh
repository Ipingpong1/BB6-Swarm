#!/bin/sh
# Soundness runs of every s2 search on the 99 strong-set halters that s8-referee added after my
# first strong-set runs (analysis/s2/s8_strong_extra99.txt), same variants as on the first 824.
set -e
L=analysis/s2/s8_strong_extra99.txt
O=analysis/s2/sweeps
P=${PROCS:-4}
python3 tools_s2/sweep.py $L $O/s8xA "1:3:3,1:4:4,2:2:2,2:3:3,2:4:4,3:2:2,3:3:3,4:2:2" --procs $P --budget 100000 > $O/s8xA.log 2>&1
python3 tools_s2/sweep.py $L $O/s8xA3 "2:5:5,3:5:5,4:4:4,5:3:3,6:2:2" --procs $P --budget 3000000 > $O/s8xA3.log 2>&1
python3 tools_s2/sweep_pds.py $L $O/s8xP "1:4,1:8,1:12,2:2,2:4,3:2,4:1" --procs $P > $O/s8xP.log 2>&1
python3 tools_s2/sweep_pds.py $L $O/s8xPf "1:8,2:3,3:2" --family ngflag1 --procs $P > $O/s8xPf.log 2>&1
python3 tools_s2/sweep_pds.py $L $O/s8xPr "1:4,2:2" --family runsmod2 --procs $P > $O/s8xPr.log 2>&1
python3 tools_s2/wsweep.py $L $O/s8xW "1:1:1,1:2:2,2:1:1" --procs $P > $O/s8xW.log 2>&1
python3 tools_s2/tnf_sweep.py $L $O/s8xT "2:4:40:2000,3:3:40:2000" --procs $P > $O/s8xT.log 2>&1
python3 tools_s2/cegar_sweep.py $L $O/s8xC 1 40 --procs $P > $O/s8xC.log 2>&1
python3 tools_s2/shape_sweep.py $L $O/s8xShape "20000:7:0:50000,200000:97:0:50000,200000:97:3:50000,2000000:997:0:50000" --procs $P --secs 120 > $O/s8xShape.log 2>&1
echo ALLDONE
