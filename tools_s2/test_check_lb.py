#!/usr/bin/env python3
"""test_check_lb.py -- mutation test for check_lb.py: every certificate in the input must be VALID and
mutated certificates should be rejected; accepted mutants are printed for manual review.
    python3 test_check_lb.py CERTS.jsonl [seed]"""
import copy
import json
import random
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_lb


def mutants(c, rng):
    out = []
    def mk(name, f):
        d = copy.deepcopy(c)
        f(d)
        out.append((name, d))
    i = rng.randrange(len(c["witnesses"]))
    mk("steps+1", lambda d: d["witnesses"][i].__setitem__(2, d["witnesses"][i][2] + 1))
    if c["witnesses"][i][2] > 0:
        mk("steps-1", lambda d: d["witnesses"][i].__setitem__(2, d["witnesses"][i][2] - 1))
    mk("drop_witness", lambda d: d["witnesses"].pop(i))
    w0 = c["witnesses"][i]
    t0 = w0[3] if len(w0) > 3 else 1
    mk("t+1", lambda d: d["witnesses"].__setitem__(i, [w0[0], w0[1], w0[2], t0 + 1]))
    if t0 > 1:
        mk("t-1", lambda d: d["witnesses"].__setitem__(i, [w0[0], w0[1], w0[2], t0 - 1]))
    mk("N+1", lambda d: d.__setitem__("N", d["N"] + 1))
    mk("sign_flip", lambda d: d["witnesses"][i].__setitem__(1, "-" if d["witnesses"][i][1] == "+" else "+"))
    mk("run_start+1", lambda d: d.__setitem__("run_start", d["run_start"] + 1))
    mk("run_start-1", lambda d: d.__setitem__("run_start", d["run_start"] - 1))
    mk("e+1", lambda d: d.__setitem__("e", d["e"] + 1))
    mk("side_flip", lambda d: d.__setitem__("side", "R" if d["side"] == "L" else "L"))
    mk("T0+1", lambda d: d.__setitem__("T0", d["T0"] + 1))
    mk("T0-1", lambda d: d.__setitem__("T0", d["T0"] - 1))
    if c.get("k", 1) > 1:
        mk("grid+1", lambda d: d.__setitem__("grid", (d["grid"] + 1) % d["k"]))
        mk("k+1", lambda d: d.__setitem__("k", d["k"] + 1))
        mk("k=1", lambda d: d.__setitem__("k", 1))
    j = rng.randrange(len(c["w"]))
    mk("w_bitflip", lambda d: d.__setitem__("w", d["w"][:j] + ("1" if d["w"][j] == "0" else "0") + d["w"][j + 1:]))
    mk("w_doubled_e_same", lambda d: d.__setitem__("w", d["w"] * 2))
    # machine mutation: change the halting transition's neighbour (a different machine)
    m = c["machine"]
    pos = [k for k, ch in enumerate(m) if ch in "LR"]
    k = rng.choice(pos)
    mk("machine_dirflip", lambda d: d.__setitem__("machine", m[:k] + ("R" if m[k] == "L" else "L") + m[k + 1:]))
    return out


def main():
    rng = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    certs = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
    nvalid = 0
    tot = rej = 0
    acc = []
    for c in certs:
        ok, why = check_lb.check(c)
        assert ok, (c["machine"], why)
        nvalid += 1
        for name, d in mutants(c, rng):
            try:
                ok, why = check_lb.check(d)
            except Exception as ex:
                ok, why = False, "exception %r" % ex
            tot += 1
            if ok:
                acc.append((name, c["machine"], c["side"], c["N"], why))
            else:
                rej += 1
    print("originals valid %d/%d; mutants rejected %d/%d" % (nvalid, len(certs), rej, tot))
    for a in acc:
        print("ACCEPTED MUTANT", a)


if __name__ == "__main__":
    main()
