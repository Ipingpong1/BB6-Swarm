#!/usr/bin/env python3
"""s3-counters: extract the macro recurrence (phase graph + exact affine maps) from simulation.
Macro events = edge events (head facing the infinite blank).  Phase = abstract shape (exponents >= thr
abstracted).  For each phase transition s -> t observed, fit every output exponent as an exact affine
function of the input exponents (integer/rational coefficients), first globally, then per residue class
(mod 2, 3, 4) of one input exponent.  Exploration tool; prints a summary.
usage: recur.py <machine> [ops] [thr]"""
import sys, os, itertools
from fractions import Fraction
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fastsim import Sim, all_words, Halted, canon
from autoshape import abstract

def events(m, ops, thr=3):
    s = Sim(m, all_words(2)); out = []
    try:
        for i in range(ops):
            s.op()
            if i % 500 == 0: s.compress()
            if (s.d == -1 and not s.L) or (s.d == 1 and not s.R):
                key, ex = abstract(canon(s.L), canon(s.R), s.q, s.d, thr)
                out.append((key, tuple(ex), s.steps))
    except Halted as h:
        return out, 'HALT'
    return out, s.steps

def solve(X, y):
    """exact rational solution of X b = y (X rows = samples with leading 1); None if inconsistent."""
    n = len(X[0])
    rows = [list(map(Fraction, r)) + [Fraction(v)] for r, v in zip(X, y)]
    piv = []; r = 0
    for c in range(n):
        p = next((i for i in range(r, len(rows)) if rows[i][c] != 0), None)
        if p is None: continue
        rows[r], rows[p] = rows[p], rows[r]
        pv = rows[r][c]; rows[r] = [x / pv for x in rows[r]]
        for i in range(len(rows)):
            if i != r and rows[i][c] != 0:
                f = rows[i][c]; rows[i] = [a - f * b for a, b in zip(rows[i], rows[r])]
        piv.append(c); r += 1
    for i in range(r, len(rows)):
        if rows[i][n] != 0: return None
    b = [Fraction(0)] * n
    for i, c in enumerate(piv): b[c] = rows[i][n]
    return b, len(piv) == n

def fit(samples):
    """samples: list of (invec, outvec). returns per-output affine coefficient lists or None."""
    if not samples: return None
    nin = len(samples[0][0]); nout = len(samples[0][1])
    X = [[1] + list(a) for a, b in samples]
    res = []
    for j in range(nout):
        y = [b[j] for a, b in samples]
        if len(set(y)) == 1: res.append(([Fraction(y[0])] + [Fraction(0)] * nin, True)); continue
        s = solve(X, y)
        if s is None: return None
        res.append(s)
    return res

def fmt_affine(coefs, names):
    c0 = coefs[0]; parts = []
    for k, n in zip(coefs[1:], names):
        if k == 0: continue
        parts.append(('%s' % n) if k == 1 else ('%s*%s' % (k, n)))
    if c0 != 0 or not parts: parts.append(str(c0))
    return ' + '.join(parts)

def analyze(m, ops=400000, thr=3, show=True, minsamp=3):
    ev, info = events(m, ops, thr)
    trans = defaultdict(list)
    for (k1, e1, t1), (k2, e2, t2) in zip(ev, ev[1:]):
        trans[(k1, k2)].append((e1, e2))
    report = []; nexact = 0; nres = 0; nfail = 0
    for (k1, k2), smp in sorted(trans.items(), key=lambda x: -len(x[1])):
        if len(smp) < minsamp: continue
        names = ['x%d' % i for i in range(len(smp[0][0]))]
        f = fit(smp)
        if f is not None and all(u for _, u in f):
            nexact += 1
            report.append(('EXACT', len(smp), k1, k2, ['y%d = %s' % (j, fmt_affine(c, names)) for j, (c, u) in enumerate(f)]))
            continue
        # residue classes
        done = False
        for i in range(len(names)):
            for q in (2, 3, 4):
                groups = defaultdict(list)
                for a, b in smp: groups[a[i] % q].append((a, b))
                fits = {r: fit(g) for r, g in groups.items()}
                if all(v is not None for v in fits.values()) and len(groups) > 1:
                    nres += 1; done = True
                    rep = []
                    for r, ff in sorted(fits.items()):
                        rep.append('x%d=%d mod %d: ' % (i, r, q) + '; '.join('y%d = %s' % (j, fmt_affine(c, names)) for j, (c, u) in enumerate(ff)))
                    report.append(('RESIDUE', len(smp), k1, k2, rep)); break
            if done: break
        if not done:
            nfail += 1; report.append(('NOFIT', len(smp), k1, k2, [str(smp[:3])]))
    if show:
        print('machine', m, 'events', len(ev), 'info', info, 'shapes', len(set(k for k, _, _ in ev)),
              'transitions', len(trans), 'exact', nexact, 'residue', nres, 'nofit', nfail)
        for r in report[:40]:
            print(' %-7s n=%-5d %s  -->  %s' % (r[0], r[1], r[2], r[3]))
            for l in r[4]: print('          ', l[:300])
    return ev, trans, report, (nexact, nres, nfail)

if __name__ == '__main__':
    m = sys.argv[1]; ops = int(sys.argv[2]) if len(sys.argv) > 2 else 400000
    thr = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    analyze(m, ops, thr)
