"""mapfit.py: for every machine, look for a shape whose successive occurrences obey an exact
Collatz-like map  N' = (p N + c_r) / q  with c_r depending only on N mod m  (m in {1..12}),
and report maps that are consistent on all observed pairs.  Exploration only (no proofs).
usage: python3 mapfit.py <dir with id.txt from tools_s5/simple> [min_pairs]
"""
import sys, os, re
from fractions import Fraction
from collections import defaultdict

TOK = re.compile(r'^(\*?)\(([01]+)\)\^(\d+)$')

def parse(line):
    p = line.split()
    if len(p) < 4 or not p[0].isdigit(): return None
    t, side = int(p[0]), p[2]
    shape, exps = [], []
    for tk in p[3:]:
        m = TOK.match(tk)
        if m:
            shape.append('%s(%s)^#' % (m.group(1), m.group(2))); exps.append(int(m.group(3)))
        else:
            shape.append(tk)
    return t, side, ' '.join(shape), exps

def best_ratio(pairs):
    big = [(a, b) for a, b in pairs if a >= 50]
    if len(big) < 3: return None
    r = sorted(Fraction(b, a) for a, b in big)[len(big) // 2]
    return r.limit_denominator(9)

def fit(pairs):
    r = best_ratio(pairs)
    if r is None or r <= 1: return None
    p, q = r.numerator, r.denominator
    best = None
    for m in range(1, 13):
        if m % q: continue
        cs = defaultdict(set)
        for a, b in pairs:
            cs[a % m].add(q * b - p * a)
        bad = sum(len(v) - 1 for v in cs.values())
        if best is None or bad < best[0] or (bad == best[0] and m < best[1]):
            best = (bad, m, {k: sorted(v) for k, v in cs.items()})
    return (p, q) + best

def main():
    d = sys.argv[1]
    mp = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    out = []
    for f in sorted(os.listdir(d)):
        mid = f[:-4]
        groups = defaultdict(list)
        for line in open(os.path.join(d, f)):
            r = parse(line)
            if r: groups[(r[1], r[2])].append((r[0], r[3]))
        for (side, shape), occ in groups.items():
            if len(occ) < mp + 1 or not occ[0][1]: continue
            n = len(occ[0][1])
            for j in range(n):
                seq = [e[j] for _, e in occ]
                if max(seq) < 100: continue
                pairs = list(zip(seq, seq[1:]))
                # ignore pairs that decrease (phase resets) - report them separately
                up = [(a, b) for a, b in pairs if b > a]
                if len(up) < mp: continue
                fr = fit(up)
                if not fr: continue
                p, q, bad, m, cs = fr
                resets = len(pairs) - len(up)
                out.append((bad, resets, -len(up), mid, side, shape, j, p, q, m, cs, seq[:6], seq[-2:]))
    out.sort()
    for o in out[:int(sys.argv[3]) if len(sys.argv) > 3 else 80]:
        bad, resets, nup, mid, side, shape, j, p, q, m, cs, s0, s1 = o
        csd = ' '.join('%d:%s' % (k, v if len(v) <= 3 else v[:3] + ['..']) for k, v in sorted(cs.items()))
        print('bad=%d resets=%d pairs=%d id=%s %s exp%d  N\'=(%dN+c)/%d mod %d {%s}  %s..%s | %s' % (
            bad, resets, -nup, mid, side, j, p, q, m, csd, s0, s1, shape[:90]))

main()
