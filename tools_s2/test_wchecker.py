#!/usr/bin/env python3
"""One-directional differential test for check_wctl: whenever it says VALID, an independent brute
force (explicit words up to N blocks, explicit weights, explicit cell-level step from brute_check)
must find no violation.  Also reports how often mutated certificates are rejected.
    python3 test_wchecker.py NTRIALS SEED"""
import itertools, json, random, sys, os, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_wctl, ctl_lib, wctl_lib
from brute_check import parse, explicit_step
from test_checker import rand_machine, rand_dfa

def wmember(c, u, h, v):
    s = W = 0
    for x in u:
        W += c["wleft"][s][x]; s = c["left"][s][x]
    r = 0
    for x in v[::-1]:
        W += c["wright"][r][x]; r = c["right"][r][x]
    for e in c["accept"]:
        if (e[0], e[1], e[2], e[3], e[4]) == (s,) + tuple(h) + (r,):
            if (e[5] is None or e[5] <= W) and (e[6] is None or W <= e[6]):
                return True
    return False

def wbrute(c, N):
    nst, tr = parse(c["machine"]); k = c["k"]; A = 1 << k
    words = [list(w) for n in range(N + 1) for w in itertools.product(range(A), repeat=n)]
    for q in range(nst):
        for sd in (0, 1):
            for a in range(A):
                h = (q, sd, a)
                for u in words:
                    for v in words:
                        if not wmember(c, u, h, v): continue
                        res = explicit_step(tr, k, u, h, v, nst * k * A + 5)
                        if res == "HALT": return False, ("halt", u, h, v)
                        if res == "LOOP": continue
                        if not wmember(c, *res): return False, ("open", u, h, v, res)
    return True, "ok"

ntr, seed = int(sys.argv[1]), int(sys.argv[2])
rng = random.Random(seed)
st = {"valid_ok": 0, "BUG": 0, "invalid": 0, "mut_rejected": 0, "mut_accepted_ok": 0}
for it in range(ntr):
    mach = rand_machine(rng, rng.choice([2, 3, 4]), p_halt=rng.choice([0.0, 0.15]))
    k = rng.choice([1, 1, 2]); A = 1 << k
    n, m = rng.choice([1, 2, 3]), rng.choice([1, 2, 3])
    L, R = rand_dfa(rng, n, A, True), rand_dfa(rng, m, A, True)
    wl = [[rng.choice([0, 0, 1, -1]) for _ in range(A)] for _ in range(n)]
    wr = [[rng.choice([0, 0, 1, -1]) for _ in range(A)] for _ in range(m)]
    ns, de = ctl_lib.parse_machine(mach)
    tab = ctl_lib.macro_table(de, ns, k)
    side = rng.choice("LR"); steps = rng.choice([0, 0, 3])
    try:
        stt, W0 = wctl_lib.start_tw(de, k, L, R, wl, wr, steps, side)
    except ValueError:
        continue
    I, why = wctl_lib.wclosure(tab, k, L, R, wl, wr, stt, W0, widen_after=rng.choice([1, 3, 6]))
    if I is None:
        st["invalid"] += 1
        continue
    c = wctl_lib.make_wcert(mach, k, L, R, wl, wr, I, steps, side)
    for variant in range(3):
        d = copy.deepcopy(c)
        if variant == 1 and d["accept"]:   # shrink one interval
            e = rng.choice(d["accept"])
            if e[5] is not None and e[6] is not None and e[6] > e[5]: e[6] -= 1
            elif e[5] is None: e[5] = -3
            elif e[6] is None: e[6] = e[5] + 2
            else: d["accept"].remove(e)
        if variant == 2 and len(d["accept"]) > 1:
            d["accept"].remove(rng.choice(d["accept"]))
        ok, why = check_wctl.check(d)
        if ok:
            bok, bwhy = wbrute(json.loads(json.dumps(d)), 2 if k == 2 else 3)
            if not bok:
                st["BUG"] += 1; print("BUG", mach, k, variant, bwhy)
            elif variant == 0: st["valid_ok"] += 1
            else: st["mut_accepted_ok"] += 1
        elif variant == 0:
            st["BUG"] += 1; print("closure cert rejected (finder/checker mismatch)", mach, k, why)
        else:
            st["mut_rejected"] += 1
print(st)
