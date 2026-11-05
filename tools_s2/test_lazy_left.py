#!/usr/bin/env python3
"""
test_lazy_left.py -- differential test: lazy_left.search vs exhaustive enumeration (enum_left).

For random machines (random 2..6-state machines, some with halting transitions, and random 6-state
non-halters), for both orientations: exhaustive = some DFA with <= NMAX states (canonical
enumeration) makes pds_complete.complete return FOUND; lazy = lazy_left.search returns FOUND.  They
must agree (lazy NONE <=> exhaustive none); every lazy certificate passes check_ctl.

    python3 test_lazy_left.py NTRIALS NMAX SEED
"""
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_ctl
import enum_left
import lazy_left
import pds_complete
from test_checker import rand_machine
from test_lb_consistency import rand_machine as rand6, nonhalt


def main():
    ntr, nmax, seed = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    rng = random.Random(seed)
    dfas = []
    for n in range(1, nmax + 1):
        dfas += enum_left.canonical_dfas(n)
    st = {"both_found": 0, "both_none": 0, "DISAGREE": 0, "lazy_incomplete": 0, "bad_cert": 0}
    for it in range(ntr):
        if rng.random() < 0.5:
            mach = rand_machine(rng, rng.choice([2, 3, 4, 5]), p_halt=rng.choice([0.0, 0.1, 0.2]))
        else:
            while True:
                mach = rand6(rng)
                if nonhalt(mach, 2000):
                    break
        for orient in ("orig", "mirror"):
            m = mach if orient == "orig" else pds_complete.mirror(mach)
            ex = False
            hp = False
            for d in dfas:
                r, info = pds_complete.complete(m, 1, d, 0, "L")
                if r == "HALTS_IN_PREFIX":
                    hp = True
                    break
                if r == "FOUND":
                    ex = True
                    break
            if hp:
                continue
            lz, info = lazy_left.search(m, nmax)
            if lz == "INCOMPLETE":
                st["lazy_incomplete"] += 1
                print("lazy incomplete", m, info)
                continue
            if lz == "FOUND":
                ok, why = check_ctl.check(json.loads(json.dumps(info)))
                if not ok:
                    st["bad_cert"] += 1
                    print("BAD CERT", m, why)
            if (lz == "FOUND") != ex:
                st["DISAGREE"] += 1
                print("DISAGREE", m, "lazy", lz, "exhaustive", ex)
            elif ex:
                st["both_found"] += 1
            else:
                st["both_none"] += 1
    print(st)


if __name__ == "__main__":
    main()
