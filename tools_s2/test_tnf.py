#!/usr/bin/env python3
"""TNF partial-DFA search vs SAT: with unlimited defined transitions, TNF must find a certificate iff
SAT finds one for some sizes <= (n, m).   python3 test_tnf.py NTRIALS SEED"""
import random, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import find_ctl_sat, tnf_search
from test_checker import rand_machine
ntr, seed = int(sys.argv[1]), int(sys.argv[2])
rng = random.Random(seed)
st = {"both": 0, "neither": 0, "sat_only": 0, "tnf_only": 0, "tnf_limit": 0}
for it in range(ntr):
    mach = rand_machine(rng, rng.choice([2, 3, 4, 5]), p_halt=rng.choice([0.0, 0.15]))
    k, n, m = rng.choice([(1, 2, 2), (1, 3, 2), (1, 3, 3), (2, 2, 2), (2, 3, 2), (3, 2, 2)])
    side = rng.randrange(2)
    sat = any(find_ctl_sat.search(mach, k, a, b, 0, side)[0] == "FOUND"
              for a in range(1, n + 1) for b in range(1, m + 1))
    c, s = tnf_search.search(mach, k, n, m, 10 ** 6, node_limit=200000, side=side)
    tnf = c is not None
    if not tnf and s["nodes"] >= 200000:
        st["tnf_limit"] += 1
        continue
    key = "both" if sat and tnf else "neither" if not sat and not tnf else "sat_only" if sat else "tnf_only"
    st[key] += 1
    if key in ("sat_only", "tnf_only"):
        print(key, mach, k, n, m, side)
print(st)
