#!/usr/bin/env python3
"""Cross-test pds_complete against exhaustive right-DFA enumeration (fixed random left DFA).
pds is complete for its left DFA, so: enum finds a right DFA  =>  pds must report FOUND.
Every pds FOUND certificate must pass check_ctl.   python3 test_pds.py NTRIALS SEED"""
import random, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ctl_lib, check_ctl, pds_complete
from test_checker import rand_machine, rand_dfa
from test_finder_complete import all_dfas
ntr, seed = int(sys.argv[1]), int(sys.argv[2])
rng = random.Random(seed)
st = {"both": 0, "pds_only": 0, "neither": 0, "BUG_enum_only": 0, "BUG_check": 0}
for it in range(ntr):
    mach = rand_machine(rng, rng.choice([2, 3, 4, 5]), p_halt=rng.choice([0.0, 0.1, 0.2]))
    k = rng.choice([1, 1, 2, 3])
    A = 1 << k
    n = rng.choice([1, 2, 3]) if k < 3 else rng.choice([1, 2])
    left = rand_dfa(rng, n, A, rng.random() < 0.7)
    side = rng.choice("LR")
    steps = rng.choice([0, 0, 2, 5])
    ns, de = ctl_lib.parse_machine(mach)
    tab = ctl_lib.macro_table(de, ns, k)
    res, info = pds_complete.complete(mach, k, left, steps, side)
    if res == "HALTS_IN_PREFIX":
        continue
    if res == "FOUND":
        ok, why = check_ctl.check(json.loads(json.dumps(info)))
        if not ok:
            st["BUG_check"] += 1
            print("BUG_check", mach, k, left, side, steps, why)
    enum = False
    for m in ([1, 2, 3] if k == 1 else [1, 2]):
        for R in all_dfas(m, A):
            s0 = ctl_lib.start_tuple(de, k, left, R, steps, side)
            acc, bad = ctl_lib.closure(tab, k, left, R, start=s0)
            if acc is not None:
                enum = True
                break
        if enum:
            break
    if enum and res != "FOUND":
        st["BUG_enum_only"] += 1
        print("BUG_enum_only", mach, k, left, side, steps, res)
    elif enum:
        st["both"] += 1
    elif res == "FOUND":
        st["pds_only"] += 1
    else:
        st["neither"] += 1
print(st)
