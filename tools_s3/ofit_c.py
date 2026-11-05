#!/usr/bin/env python3
"""s3-counters: overflow-type detection with cfammap (C).  input: TSV id, machine, family key."""
import sys, os, subprocess
from fractions import Fraction
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
def run(m, key, n1=200, maxs=30000000):
    r = subprocess.run([os.path.join(HERE, 'cfammap'), m, key, '3', str(n1), str(maxs)], capture_output=True, text=True, timeout=3000)
    data = {}; halts = []; lim = []
    for l in r.stdout.splitlines():
        p = l.split()
        if len(p) >= 3 and p[1] == '->': data[int(p[0])] = int(p[2])
        elif len(p) >= 2 and p[1] == 'HALT': halts.append(int(p[0]))
        else: lim.append(int(p[0]))
    return data, halts, lim
def fit(data, halts):
    for c in range(-8, 9):
        if not halts or not all(h + c > 0 and ((h + c) & (h + c - 1)) == 0 for h in halts): continue
        cls = defaultdict(list)
        for N, v in data.items():
            M = N + c
            if M <= 0: continue
            s = 0
            while M % 2 == 0: M //= 2; s += 1
            cls[s].append((M, v))
        res = {}
        for s, pts in sorted(cls.items()):
            pts.sort()
            if len(pts) < 4: continue
            (u0, w0), (u1, w1) = pts[-2], pts[-1]; a = Fraction(w1 - w0, u1 - u0); b = w0 - a * u0
            exc = [(u, w) for u, w in pts if w != a * u + b]
            res[s] = (a, b, len(pts), len(exc))
        return c, res
    return None, None
if __name__ == '__main__':
    seen = set()
    for l in open(sys.argv[1]):
        mid, m, key = l.rstrip('\n').split('\t')
        if (mid, key) in seen: continue
        seen.add((mid, key))
        data, halts, lim = run(m, key)
        c, res = fit(data, halts)
        tag = 'OVERFLOW c=%d' % c if c is not None else 'irregular'
        print('%s\t%s\t%s\thalts=%s\tlimit=%d\t%s' % (mid, key, tag, halts[:12], len(lim),
              '; '.join('s=%d:%s*u+%s(n=%d,exc=%d)' % (s, a, b, n, e) for s, (a, b, n, e) in (res or {}).items())), flush=True)
