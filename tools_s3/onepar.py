#!/usr/bin/env python3
"""s3-counters: one-parameter macro maps.  For each 1-exponent edge shape K on the trajectory, tabulate
N -> (next 1-exponent shape K', N') by exact simulation for N in [lo, hi]; fit N' as an affine function
of N per residue class mod q (q = 1, 2, 3, 4, 6, 8, 16); report halting N.
usage: onepar.py <machine> [lo] [hi] [maxops]"""
import sys, os
from fractions import Fraction
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sweep import traj_keys
from fammap import step_family

def fit_res(pairs):
    """pairs [(N, N')]: smallest q such that within each residue class N' = aN + b exactly."""
    for q in (1, 2, 3, 4, 6, 8, 16):
        cls = defaultdict(list)
        for n, v in pairs: cls[n % q].append((n, v))
        rules = {}; ok = True
        for r, lst in cls.items():
            if len(lst) < 2: ok = False; break
            (n0, v0), (n1, v1) = lst[0], lst[1]
            a = Fraction(v1 - v0, n1 - n0); b = v0 - a * n0
            if any(v != a * n + b for n, v in lst): ok = False; break
            rules[r] = (a, b)
        if ok: return q, rules
    return None, None

def onepar(m, lo=3, hi=40, maxops=300000, show=True):
    keys = traj_keys(m, 300000, 1)
    one = [k for k, v in keys.items() if len(v[0]) == 1]
    out = {}
    for K in one:
        res = defaultdict(list); halts = []; lim = []
        for N in range(lo, hi + 1):
            r = step_family(m, K, (N,), set(one), maxops)
            if r[0] == 'ok': res[r[1]].append((N, r[2][0]))
            elif r[0] == 'HALT': halts.append(N)
            else: lim.append(N)
        out[K] = (res, halts, lim)
        if show:
            print('FAMILY %s  (seen %d times)  halts at %s  limit %s' % (K, len(keys[K]), halts, lim[:10]))
            for K2, pairs in res.items():
                q, rules = fit_res(pairs)
                desc = ('q=%d ' % q + '; '.join('N=%d mod %d: %s*N+%s' % (r, q, a, b) for r, (a, b) in sorted(rules.items()))) if q else 'NOFIT ' + str(pairs[:8])
                print('    -> %-40s n=%-3d %s' % (K2, len(pairs), desc[:250]))
    return out

if __name__ == '__main__':
    m = sys.argv[1]
    onepar(m, int(sys.argv[2]) if len(sys.argv) > 2 else 3, int(sys.argv[3]) if len(sys.argv) > 3 else 40,
           int(sys.argv[4]) if len(sys.argv) > 4 else 300000)
