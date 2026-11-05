#!/usr/bin/env python3
"""
test_fool_consistency.py -- falsification test linking check_ctl and check_fool.

Theory: if check_ctl accepts a ctl-macro-v1 certificate with k = 1 and start at step 0 for machine M,
whose left DFA has n reachable states (right DFA: m), then check_fool must NOT accept a ctl-fool-v1
certificate for M with side L and N >= n (side R and N >= m).  A violation means a bug in check_ctl,
check_fool, or the argument.

Machines: random 6-state machines with one or two undefined transitions that do not halt within
20,000 steps; bounds from the fool binary (small T0, both sampling modes), re-checked by check_fool;
certificates from the SAT search (k = 1, sizes up to 4+4, start side L at step 0).

    python3 test_fool_consistency.py FOOL_BINARY NMACHINES SEED [FOOLCUT_BINARY]
(with FOOLCUT_BINARY, ctl-fool-v2 bounds with cuts are tested as well)
"""
import json
import os
import random
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_ctl
import check_fool
import find_ctl_sat
import fool_export
from test_lb_consistency import rand_machine, nonhalt, reach


def main():
    fbin, NM, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    rng = random.Random(seed)
    pool = []
    tries = 0
    while len(pool) < NM:
        tries += 1
        m = rand_machine(rng)
        if nonhalt(m, 20000):
            pool.append(m)
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        for i, m in enumerate(pool):
            f.write("c%d %s\n" % (i, m))
        fn = f.name
    best = {}
    nb = nrej = 0
    runs = [[fbin, fn, "200", "80", "7", "2000", "0"], [fbin, fn, "50", "80", "1", "2000", "1"]]
    if len(sys.argv) > 4:
        runs.append([sys.argv[4], fn, "200", "40", "7", "2000", "3"])
    nv2 = 0
    for cmd in runs:
        out = subprocess.run(cmd, capture_output=True, text=True).stdout
        for line in out.splitlines():
            c = fool_export.parse(line, 1)
            if not c:
                continue
            ok, why = check_fool.check(c)
            if not ok:
                nrej += 1
                print("fool bound rejected by check_fool:", c["machine"], why)
                continue
            nb += 1
            nv2 += c["format"] == "ctl-fool-v2"
            key = (c["machine"], c["side"])
            if c["N"] > best.get(key, 0):
                best[key] = c["N"]
    os.unlink(fn)
    machines = sorted(set(m for m, _ in best))
    viol = tested = tight = nontriv = 0
    ncert = 0
    for m in machines:
        cert = None
        for (n, mm) in ((1, 1), (2, 2), (3, 3), (4, 4)):
            st, cert = find_ctl_sat.search(m, 1, n, mm, budget=300000, side=0)
            if st == "FOUND":
                break
            cert = None
        if cert is None:
            continue
        ok, why = check_ctl.check(json.loads(json.dumps(cert)))
        assert ok, why
        ncert += 1
        sizes = {"L": reach(cert["left"]), "R": reach(cert["right"])}
        for side in ("L", "R"):
            if (m, side) not in best:
                continue
            tested += 1
            N = best[m, side]
            nontriv += sizes[side] > 1
            tight += N == sizes[side] - 1
            if N >= sizes[side]:
                viol += 1
                print("VIOLATION", m, side, "N", N, "certificate side size", sizes[side])
    print("(v2 bounds with cuts among the valid ones: %d)" % nv2)
    print("random non-halters %d (of %d tries); valid fooling bounds %d (rejected %d) on %d machines; "
          "SAT-certified among those %d; bound/certificate pairs tested %d (side size > 1: %d, "
          "N = size-1: %d); VIOLATIONS %d" % (len(pool), tries, nb, nrej, len(machines), ncert, tested,
                                              nontriv, tight, viol))


if __name__ == "__main__":
    main()
