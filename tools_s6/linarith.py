"""Exact linear arithmetic over the integers (sound for INFEASIBILITY / ENTAILMENT proofs).
A constraint is (coeffs, c): coeffs = tuple of (var, int) sorted by var, meaning sum(a*v) + c >= 0.
Fourier-Motzkin elimination with gcd tightening (valid for integer points).  If FM blows past `cap`
constraints we answer 'not proven' (conservative)."""
from math import gcd

def mk(d, c):
    return (tuple(sorted((v, a) for v, a in d.items() if a != 0)), c)

def tighten(con):
    co, c = con
    if not co:
        return con
    g = 0
    for _, a in co: g = gcd(g, abs(a))
    if g > 1:
        co = tuple((v, a // g) for v, a in co)
        c = c // g              # floor division: sum (a/g) x >= ceil(-c/g)  <=>  ... + floor(c/g) >= 0
    return (co, c)

def negate(con):
    co, c = con
    return (tuple((v, -a) for v, a in co), -c - 1)

def _dominate(S):
    best = {}
    for co, c in S:
        b = best.get(co)
        if b is None or c < b: best[co] = c
    # contradiction between opposite constraints a.x + c1 >= 0, -a.x + c2 >= 0 with c1 + c2 < 0
    for co, c in best.items():
        neg = tuple((v, -a) for v, a in co)
        if neg in best and c + best[neg] < 0:
            return None
    return {(co, c) for co, c in best.items()}

def infeasible(cons, cap=4000):
    """True only if the conjunction has no integer solution (proof); False = not proven."""
    S = set()
    for con in cons:
        con = tighten(con)
        if not con[0]:
            if con[1] < 0: return True
            continue
        S.add(con)
    while S:
        S = _dominate(S)
        if S is None: return True
        if not S: return False
        # trivial contradiction check: pairs a.x + c1 >= 0 and -a.x + c2 >= 0 with c1 + c2 < 0
        occ = {}
        for co, c in S:
            for v, a in co:
                p = occ.setdefault(v, [0, 0])
                if a > 0: p[0] += 1
                else: p[1] += 1
        v = min(occ, key=lambda x: occ[x][0] * occ[x][1] - occ[x][0] - occ[x][1])
        pos, neg, rest = [], [], []
        for con in S:
            a = dict(con[0]).get(v, 0)
            (pos if a > 0 else neg if a < 0 else rest).append(con)
        new = set(rest)
        for p in pos:
            ap = dict(p[0])[v]
            for nn in neg:
                an = -dict(nn[0])[v]
                d = {}
                for x, a in p[0]: d[x] = d.get(x, 0) + a * an
                for x, a in nn[0]: d[x] = d.get(x, 0) + a * ap
                d.pop(v, None)
                con = tighten(mk(d, p[1] * an + nn[1] * ap))
                if not con[0]:
                    if con[1] < 0: return True
                    continue
                new.add(con)
                if len(new) > cap: return False
        S = new
    return False

def entails(P, phi, cap=4000):
    return infeasible(list(P) + [negate(phi)], cap)

def subst(con, exprs):
    """Substitute vars by affine exprs ({var: coeff, None: const}); returns constraint over new vars."""
    co, c = con
    d = {}; const = c
    for v, a in co:
        e = exprs[v]
        for x, b in e.items():
            if x is None: const += a * b
            else: d[x] = d.get(x, 0) + a * b
    return mk(d, const)

def show(con):
    co, c = con
    s = ' + '.join(f'{a}*{v}' for v, a in co) or '0'
    return f'{s} + {c} >= 0'
