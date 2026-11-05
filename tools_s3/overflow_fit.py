#!/usr/bin/env python3
"""s3-counters: detect overflow-type macro maps.  Tabulate a one-parameter family map N -> N' (exact
simulation via fammap.step_family), check whether the halting set is {2^k - c}, and fit N' per class of the
2-adic valuation s of N + c:  N' + c' = (a_s * u + b_s) / 2  with u = (N + c) / 2^s odd.
usage: overflow_fit.py <machine> "<family key>" [Nmax] [maxops]"""
import sys, os
from fractions import Fraction
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fammap import step_family

def table(m, key, nmax, maxops):
    res = {}; halts = []; lim = []
    for N in range(3, nmax + 1):
        r = step_family(m, key, (N,), {key}, maxops)
        if r[0] == 'ok': res[N] = r[2][0]
        elif r[0] == 'HALT': halts.append(N)
        else: lim.append(N)
    return res, halts, lim

def v2(x):
    s = 0
    while x % 2 == 0 and x: x //= 2; s += 1
    return s, x

def fit_overflow(res, halts):
    out = []
    for c in range(-6, 9):
        if halts and not all(h + c > 0 and (h + c) & (h + c - 1) == 0 for h in halts): continue
        cls = defaultdict(list)
        for N, v in res.items():
            if N + c <= 0: continue
            s, u = v2(N + c); cls[(N % 2 if s == 0 else 'odd', s)].append((u, v))
        ok = True; rules = {}
        for k, pts in cls.items():
            pts = sorted(pts)
            if len(pts) < 3: continue
            (u0, w0), (u1, w1) = pts[-2], pts[-1]
            a = Fraction(w1 - w0, u1 - u0); b = w0 - a * u0
            exc = [(u, w) for u, w in pts if w != a * u + b]
            rules[k] = (a, b, len(pts), exc[:3])
        out.append((c, rules))
    return out

if __name__ == '__main__':
    m = sys.argv[1]; key = sys.argv[2]
    nmax = int(sys.argv[3]) if len(sys.argv) > 3 else 120; maxops = int(sys.argv[4]) if len(sys.argv) > 4 else 2000000
    res, halts, lim = table(m, key, nmax, maxops)
    print('halts', halts, 'limit', lim[:20], 'n', len(res))
    for c, rules in fit_overflow(res, halts):
        print('c=%d (halting set = 2^k - %d)' % (c, c) if halts else 'c=%d' % c)
        for k, (a, b, n, exc) in sorted(rules.items(), key=lambda x: str(x[0])):
            print('   class %s: N\' = %s*u + %s   (u=(N+c)/2^s)  n=%d exceptions %s' % (k, a, b, n, exc))
