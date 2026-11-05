#!/usr/bin/env python3
"""
test_checker.py -- differential test: check_ctl.check (fast, exact local conditions) versus
brute_check.brute (explicit enumeration + explicit cell simulation) on random certificates.
Any disagreement is a bug in one of them.

    python3 test_checker.py [ntrials] [seed]
"""
import copy
import random
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_ctl
import brute_check
import ctl_lib


def rand_machine(rng, nstates, p_halt=0.1):
    groups = []
    for q in range(nstates):
        g = ""
        for b in range(2):
            if rng.random() < p_halt:
                g += "---"
            else:
                g += rng.choice("01") + rng.choice("LR") + chr(65 + rng.randrange(nstates))
        groups.append(g)
    return "_".join(groups)


def rand_dfa(rng, n, A, zero_fix):
    d = [[rng.randrange(n) for _ in range(A)] for _ in range(n)]
    if zero_fix:
        d[0][0] = 0
    return d


def main():
    ntr = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    rng = random.Random(seed)
    stats = {"agree_valid": 0, "agree_invalid": 0, "disagree": 0}
    for it in range(ntr):
        nst = rng.choice([2, 2, 3, 3, 4, 6])
        mach = rand_machine(rng, nst, p_halt=rng.choice([0.0, 0.1, 0.25]))
        k = rng.choice([1, 1, 2, 2, 3])
        A = 1 << k
        n, m = rng.choice([1, 2, 2, 3]), rng.choice([1, 2, 2, 3])
        if k == 3:
            n, m = min(n, 2), min(m, 2)
        zf = rng.random() < 0.6
        left, right = rand_dfa(rng, n, A, zf), rand_dfa(rng, m, A, zf)
        nstates, delta = ctl_lib.parse_machine(mach)
        tab = ctl_lib.macro_table(delta, nstates, k)
        steps = rng.choice([0, 0, 0, 1, 3, 7])
        side = rng.choice("LR")
        st = ctl_lib.start_tuple(delta, k, left, right, steps, side)
        if st is None:
            continue
        acc, bad = ctl_lib.closure(tab, k, left, right, start=st)
        if acc is None:
            # build an invalid certificate: the closure until it hit HALT is unknown; use random acc
            acc = set()
            for _ in range(rng.randrange(1, 12)):
                acc.add((rng.randrange(n), rng.randrange(nstates * 2 * A), rng.randrange(m)))
            acc.add(st)
        mode = rng.choice(["exact", "exact", "noise", "drop", "noise_closed"])
        acc = set(acc)
        if mode == "noise":
            for _ in range(rng.randrange(1, 4)):
                acc.add((rng.randrange(n), rng.randrange(nstates * 2 * A), rng.randrange(m)))
        elif mode == "drop" and len(acc) > 1:
            acc.discard(rng.choice(sorted(acc)))
        elif mode == "noise_closed":
            e = (rng.randrange(n), rng.randrange(nstates * 2 * A), rng.randrange(m))
            acc2, _ = ctl_lib.closure(tab, k, left, right, start=e)
            if acc2 is not None:
                acc |= acc2
        cert = ctl_lib.make_cert(mach, k, left, right, acc, steps, side)
        ok1, why1 = check_ctl.check(copy.deepcopy(cert))
        N = max(n, m)
        ok2, why2 = brute_check.brute(copy.deepcopy(cert), N)
        if ok1 != ok2:
            stats["disagree"] += 1
            print("DISAGREE", mach, k, mode, ok1, why1, ok2, why2)
            with open("/tmp/claude-0/-home-user-bb6-swarm/bb954dc9-5145-5e2d-82b6-016330f2fac7/scratchpad/disagree_%d.json" % it, "w") as f:
                import json
                json.dump(cert, f)
        elif ok1:
            stats["agree_valid"] += 1
        else:
            stats["agree_invalid"] += 1
    print(stats)


if __name__ == "__main__":
    main()
