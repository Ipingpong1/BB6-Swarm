import sys, subprocess, os
from fractions import Fraction
HERE = os.path.dirname(os.path.abspath(__file__))
def tab(m, key, n1=80, maxs=30000000):
    r = subprocess.run([os.path.join(HERE, 'cfammap'), m, key, '3', str(n1), str(maxs)], capture_output=True, text=True, timeout=900)
    data = {}; lim = []
    for l in r.stdout.splitlines():
        p = l.split()
        if len(p) >= 3 and p[1] == '->': data[int(p[0])] = int(p[2])
        else: lim.append(int(p[0]))
    return data, lim
def depth(data, base):
    todo = [(1, 0)]; worst = 0; unresolved = 0
    while todo:
        mod, r = todo.pop(0)
        pts = sorted((N, v) for N, v in data.items() if N % mod == r)
        if len(pts) < 3: continue
        (a0, b0), (a1, b1) = pts[0], pts[1]; a = Fraction(b1 - b0, a1 - a0); b = b0 - a * a0
        if all(v == a * N + b for N, v in pts): worst = max(worst, mod); continue
        if mod >= base ** 4: unresolved += 1; continue
        todo += [(mod * base, r + j * mod) for j in range(base)]
    return worst, unresolved
for l in open(sys.argv[1]):
    p = l.rstrip('\n').split('\t')
    if p[2] != 'NOHALT': continue
    key = p[3].split(' [seen')[0]
    data, lim = tab(p[1], key)
    d2 = depth(data, 2); d3 = depth(data, 3)
    print('%-7s %-44s lim=%-3d base2 maxmod=%-4d unres=%-3d base3 maxmod=%-4d unres=%-3d %s' % (p[0], p[1], len(lim), d2[0], d2[1], d3[0], d3[1], key), flush=True)
