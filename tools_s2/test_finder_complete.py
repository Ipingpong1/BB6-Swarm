#!/usr/bin/env python3
"""Completeness test for find_ctl_sat: for tiny sizes, enumerate ALL DFA pairs (with d(0,0)=0)
and compute the minimal closed accepted set; a certificate exists iff some pair works.  The SAT
answer (FOUND/UNSAT) must agree.  python3 test_finder_complete.py NTRIALS SEED"""
import itertools, random, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ctl_lib, find_ctl_sat
from test_checker import rand_machine

def all_dfas(n, A):
    cells = [(s, a) for s in range(n) for a in range(A) if (s, a) != (0, 0)]
    for vals in itertools.product(range(n), repeat=len(cells)):
        d = [[0] * A for _ in range(n)]
        for (s, a), v in zip(cells, vals):
            d[s][a] = v
        yield d

def exists(mach, k, n, m, side=0):
    ns, de = ctl_lib.parse_machine(mach)
    tab = ctl_lib.macro_table(de, ns, k)
    A = 1 << k
    st = (0, ctl_lib.hidx(0, side, 0, k), 0)
    for L in all_dfas(n, A):
        for R in all_dfas(m, A):
            acc, bad = ctl_lib.closure(tab, k, L, R, start=st)
            if acc is not None:
                return True
    return False

def main():
    ntr, seed = int(sys.argv[1]), int(sys.argv[2])
    rng = random.Random(seed)
    agree = dis = 0
    for it in range(ntr):
        mach = rand_machine(rng, rng.choice([2, 3, 4]), p_halt=rng.choice([0.0, 0.15]))
        k, n, m = rng.choice([(1, 2, 2), (1, 3, 2), (1, 2, 3), (2, 2, 2), (2, 1, 2), (3, 1, 1), (3, 2, 1)])
        side = rng.randrange(2)
        ex = exists(mach, k, n, m, side)
        # SAT with size <= (n, m): try all smaller sizes too (SAT asks for exactly n, m states)
        found = any(find_ctl_sat.search(mach, k, a, b, 0, side)[0] == "FOUND"
                    for a in range(1, n + 1) for b in range(1, m + 1))
        if ex == found:
            agree += 1
        else:
            dis += 1
            print("DISAGREE", mach, k, n, m, side, "enum", ex, "sat", found)
    print("agree", agree, "disagree", dis)


if __name__ == "__main__":
    main()
