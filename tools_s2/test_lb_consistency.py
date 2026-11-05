#!/usr/bin/env python3
"""
test_lb_consistency.py -- falsification test linking the two checkers.

Theory: if check_ctl accepts a ctl-macro-v1 certificate with k = 1 and start.steps <= T0 for machine M,
whose left DFA has n reachable states (right DFA: m), then check_lb must NOT accept a ctl-lb-v1
certificate for M at T0 with side L and N >= n (side R and N >= m).  A violation means a bug in
check_ctl, check_lb or the argument.

Machines: random 6-state machines with one or two undefined transitions that do not halt within
20,000 steps, certified by the SAT search (k = 1, sizes up to 4+4, start side L).  Bounds: lbpump with
small T0/T1 so that short runs give bounds at all.  Every lbpump bound is re-checked by check_lb.

    python3 test_lb_consistency.py LBPUMP_BINARY NMACHINES SEED
"""
import json
import os
import random
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_ctl
import check_lb
import find_ctl_sat
import lb_export


def rand_machine(rng):
    trs = []
    nh = rng.choice((1, 1, 2))
    holes = set(rng.sample(range(1, 12), nh))
    for i in range(12):
        if i in holes:
            trs.append("---")
        else:
            trs.append("%d%s%s" % (rng.randrange(2), rng.choice("LR"), "ABCDEF"[rng.randrange(6)]))
    return "_".join(trs[2 * q] + trs[2 * q + 1] for q in range(6))


def nonhalt(m, T):
    d = check_lb.parse_machine(m)
    r = check_lb.run(d, {}, 0, 0, T)
    return r[0] != "HALT"


def reach(dfa):
    seen = {0}
    st = [0]
    while st:
        s = st.pop()
        for t in dfa[s]:
            if t not in seen:
                seen.add(t)
                st.append(t)
    return len(seen)


def main():
    lbbin, NM, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    rng = random.Random(seed)
    # 1. random non-halters (20,000 steps); 2. keep those with ANY valid bound; 3. SAT-certify those.
    pool = []
    tries = 0
    while len(pool) < NM:
        tries += 1
        m = rand_machine(rng)
        if nonhalt(m, 20000):
            pool.append(m)
    bounds = {}
    nb = 0
    for T0 in (200, 2000, 20000):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            for i, m in enumerate(pool):
                f.write("c%d %s\n" % (i, m))
            fn = f.name
        out = subprocess.run([lbbin, fn, str(T0), "20000", "64"], capture_output=True, text=True).stdout
        os.unlink(fn)
        for line in out.splitlines():
            for c in lb_export.parse(line):
                ok, why = check_lb.check(c)
                if not ok:
                    print("lbpump bound rejected by check_lb:", c["machine"], why)
                    continue
                nb += 1
                bounds.setdefault(c["machine"], []).append(c)
    certified = {}
    for m in bounds:
        for (n, mm) in ((1, 1), (2, 2), (3, 3), (4, 4)):
            st, cert = find_ctl_sat.search(m, 1, n, mm, budget=300000, side=0)
            if st == "FOUND":
                ok, why = check_ctl.check(json.loads(json.dumps(cert)))
                assert ok, why
                certified[m] = (reach(cert["left"]), reach(cert["right"]))
                break
    viol = nontrivial = tight = tested = 0
    for m, (n, mm) in certified.items():
        for c in bounds[m]:
            tested += 1
            lim = n if c["side"] == "L" else mm
            nontrivial += lim > 1
            tight += c["N"] == lim - 1
            if c["N"] >= lim:
                viol += 1
                print("VIOLATION", m, c["side"], "N", c["N"], "cert size", lim)
    print("random non-halters %d (of %d tries); valid bounds %d on %d machines; SAT-certified among "
          "those %d; bound/certificate pairs tested %d (side size > 1: %d, N = size-1: %d); VIOLATIONS %d"
          % (len(pool), tries, nb, len(bounds), len(certified), tested, nontrivial, tight, viol))


if __name__ == "__main__":
    main()
