#!/usr/bin/env python3
"""
test_fool_independent.py -- differential test of check_fool.py (ctl-fool-v2 / v3) against an
independent re-implementation (list tape, explicit mirrored machine TEXT for side R, math.floor block
indices), on the given certificates and on all mutants of test_check_fool.mutants.  Reports every
disagreement.  (v1 certificates are not handled here; see test_check_fool.py.)

    python3 test_fool_independent.py CERTS.jsonl
"""
import json, sys, random, math
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import check_fool, test_check_fool
def parse(m):
    tr = {}
    for q, g in enumerate(m.split("_")):
        for b in (0, 1):
            t = g[3*b:3*b+3]
            tr[q, b] = None if "-" in t else (int(t[0]), 1 if t[1] == "R" else -1, ord(t[2]) - 65)
    return tr
def mirror_text(m):
    return "_".join("".join(t[0] + {"L": "R", "R": "L", "-": "-"}[t[1]] + t[2] for t in (g[:3], g[3:])) for g in m.split("_"))
def snap(tr, T, k, g):
    OFF = T + 10; tape = [0] * (2 * OFF + 1); pos = OFF; q = 0; prev = None
    for _ in range(T):
        if tr[q, tape[pos]] is None: return None
        w, d, nq = tr[q, tape[pos]]; tape[pos] = w; prev = pos; pos += d; q = nq
    if tr[q, tape[pos]] is None: return None
    bi = lambda idx: math.floor((idx - OFF - g) / k)
    if k > 1 and (prev is None or bi(prev) == bi(pos)): return None
    hbs = OFF + g + k * bi(pos)
    nzl = [i for i in range(hbs) if tape[i]]
    l0 = OFF + g + k * bi(nzl[0]) if nzl else hbs
    return tape[l0:hbs], tape[hbs:], pos - hbs, q
def indep(c):
    k, g = c.get("k", 1), c.get("grid", 0)
    m = c["machine"]
    if c["side"] == "R":
        m = mirror_text(m); g = (1 - g) % k
    tr = parse(m)
    S = {}
    for t, j in c["vertices"]:
        S[t] = snap(tr, t, k, g)
        if S[t] is None: return "not a crossing or halts"
        if j * k > len(S[t][0]): return "cut too far"
    n = len(c["vertices"]); cov = set()
    for x, y, d, s, *r in c["witnesses"]:
        rep = r[0] if r else 1
        a, b = (x, y) if d == 0 else (y, x)
        (ta, ja), (tb, jb) = c["vertices"][a], c["vertices"][b]
        wa = S[ta][0]; wb, rest, ho, qb = S[tb]
        ia, ib = len(wa) - ja * k, len(wb) - jb * k
        if rep > 1 and not (ta == tb and ia > ib): return "bad rep"
        word = wa[:ia] + wa[ib:ia] * (rep - 1) + wb[ib:]
        pad = s + 5
        tape = [0] * pad + word + rest + [0] * pad; pos = pad + len(word) + ho; q = qb
        for _ in range(s):
            tt = tr[q, tape[pos]]
            if tt is None: return "halts early"
            tape[pos] = tt[0]; pos += tt[1]; q = tt[2]
        if tr[q, tape[pos]] is not None: return "no halt"
        cov.add((x, y))
    if int(c["N"]) > n - 1: return "N too big"
    return len(cov) == n * (n - 1) // 2 or "uncovered"
if __name__ == "__main__":
    certs = [json.loads(l) for l in open(sys.argv[1])]
    rng = random.Random(5); res = {}
    agree = 0
    for c in certs:
        agree += (indep(c) is True) == check_fool.check(c)[0]
        for name, m in test_check_fool.mutants(c, rng):
            a, b = check_fool.check(m)[0], indep(m) is True
            res.setdefault((name, a, b), 0); res[(name, a, b)] += 1
    print("unmutated: checker and independent verifier agree on", agree, "/", len(certs))
    bad = {k: v for k, v in res.items() if k[1] != k[2]}
    print("mutants where check_fool and the independent verifier DISAGREE:", bad or "none")
    print("mutants accepted by both:", sum(v for k, v in res.items() if k[1] and k[2]), "rejected by both:", sum(v for k, v in res.items() if not k[1] and not k[2]))
