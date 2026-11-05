#!/usr/bin/env python3
"""s3-counters PROVER-SIDE helper (not trusted): symbolic exploration, unification, rule search,
and concrete (direct simulation) testing of rules.  Certificates it produces are checked by ccheck.py."""
import sys, os, random, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ccheck as K
from ccheck import Expr, parse_config, parse_expr, Checker, CheckError, normalize

def nrepr(c):
    n = c.copy(); n.L = list(normalize(c.L, c.Linf)); n.R = list(normalize(c.R, c.Rinf)); return repr(n)

def explore(machine, cfg, maxops=200, show=True, rules=None):
    ck = Checker(machine)
    for k, v in (rules or {}).items(): ck.rules[k] = v
    c = parse_config(cfg) if isinstance(cfg, str) else cfg
    trace = [repr(c)]
    for i in range(maxops):
        try:
            ck.basic(c)
        except CheckError as e:
            if show: print('STUCK after %d ops: %s\n  at %r' % (i, e, c))
            return c, trace, str(e)
        trace.append(repr(c))
        if show: print('%4d  %s' % (i + 1, nrepr(c)))
    return c, trace, None

# ------------------------------------------------------------ unification (prover side only)
def unify_side(C, Cinf, P, Pinf, sigma, freevars):
    """try to extend sigma so that P (outward items, exprs over pattern vars) is a prefix of C.
    Only binds pattern blocks whose exponent is k*v + c with v free.  Returns sigma or None."""
    C = list(C); P = list(P); sigma = dict(sigma)
    while P:
        p = P[0]
        if p[0] == 'r':
            e = p[2].subst(sigma)
            fv = [v for v in e.vars() if v in freevars and v not in sigma]
            if fv:
                if len(fv) > 1 or not C or C[0][0] != 'r' or C[0][1] != p[1]:
                    # allow binding to a constant if C has literal copies
                    if len(fv) == 1 and (not C or C[0][0] == 'b'):
                        v = fv[0]; k = e.t[v]; cnt = 0; w = p[1]; j = 0
                        while j + len(w) <= len(C) and all(C[j + t] == ('b', w[t]) for t in range(len(w))):
                            cnt += 1; j += len(w)
                        rest = e - Expr(0, {v: k})
                        if not rest.is_const(): return None
                        val = cnt - rest.c
                        if val < 0 or val % k: return None
                        sigma[v] = Expr(val // k); continue
                    return None
                v = fv[0]; k = e.t[v]; rest = e - Expr(0, {v: k}); d = C[0][2] - rest
                if not d.valid() or any(x % k for x in [d.c] + list(d.t.values())): return None
                sigma[v] = Expr(d.c // k, {a: b // k for a, b in d.t.items()})
                continue
        Ps = []
        for it in [p]:
            if it[0] == 'r': Ps.extend(K.mk_block(it[1], it[2].subst(sigma)))
            else: Ps.append(it)
        ck = Checker('1RA---')
        r = ck.strip(C, Cinf, Ps, Pinf and len(P) == 1)
        if r is None: return None
        C = r; P = P[1:]
        if not P and Pinf and normalize(C, Cinf): return None
    return sigma, C

def unify(c, pat, sigma0=None):
    """find sigma with pat.subst(sigma) matching config c around the head (pattern sides may be open)."""
    if (c.q, c.d) != (pat.q, pat.d): return None
    fv = pat.vars()
    for cl in (c.L, list(normalize(c.L, c.Linf))):
        for cr in (c.R, list(normalize(c.R, c.Rinf))):
            for pl in (pat.L, list(normalize(pat.L, pat.Linf))):
                for pr in (pat.R, list(normalize(pat.R, pat.Rinf))):
                    r1 = unify_side(cl, c.Linf, pl, pat.Linf, sigma0 or {}, fv)
                    if r1 is None: continue
                    r2 = unify_side(cr, c.Rinf, pr, pat.Rinf, r1[0], fv)
                    if r2 is None: continue
                    s = r2[0]
                    if set(s) >= fv: return {k: s[k] for k in fv}
    return None

# ------------------------------------------------------------ concrete testing (independent of symbolic engine)
def parse_tm(m): return K.parse_tm(m)

def concrete(cfg, vals, ctxL='', ctxR=''):
    """instantiate config with integer values -> (tape dict, head pos, state). open sides get context bits."""
    c = parse_config(cfg) if isinstance(cfg, str) else cfg
    s = {k: Expr(v) for k, v in vals.items()}
    c = c.subst(s)
    def bits(items):
        out = []
        for it in items:
            assert it[0] == 'b'; out.append(it[1])
        return out
    L = bits(c.L)[::-1]; R = bits(c.R)
    if not c.Linf: L = [int(x) for x in ctxL] + L
    if not c.Rinf: R = R + [int(x) for x in ctxR]
    tape = {}
    for i, b in enumerate(L): tape[i - len(L)] = b
    for i, b in enumerate(R): tape[i] = b
    head = 0 if c.d == 1 else -1
    return tape, head, c.q, (-len(L), len(R))

def tape_eq(t1, h1, q1, t2, h2, q2, off):
    if q1 != q2: return False
    if off is None:   # both sides blank-terminated: compare relative to the head
        a = sorted(k - h1 for k, v in t1.items() if v); b = sorted(k - h2 for k, v in t2.items() if v)
        return a == b
    if h1 != h2 + off: return False
    keys = set(t1) | set(k + off for k in t2)
    return all(t1.get(k, 0) == t2.get(k - off, 0) for k in keys)

def concrete_test(machine, lhs, rhs, varnames, trials=30, maxval=6, maxsteps=200000, seed=1):
    """direct-simulation check of a rule on random instances (random context on open sides)."""
    T = parse_tm(machine); rnd = random.Random(seed)
    for t in range(trials):
        vals = {v: rnd.randint(0, maxval) for v in varnames}
        ctxL = ''.join(rnd.choice('01') for _ in range(8)); ctxR = ''.join(rnd.choice('01') for _ in range(8))
        tape, h, q, (lo, hi) = concrete(lhs, vals, ctxL, ctxR)
        t2, h2, q2, (lo2, hi2) = concrete(rhs, vals, ctxL, ctxR)
        # alignment: the left ends of the explicit regions coincide (context bits are identical)
        pl = parse_config(lhs) if isinstance(lhs, str) else lhs
        off = (lo - lo2) if not pl.Linf else ((hi - hi2) if not pl.Rinf else None)
        found = False
        for step in range(maxsteps + 1):
            if tape_eq(tape, h, q, t2, h2, q2, off): found = True; break
            b = tape.get(h, 0); tr = T[(q, b)]
            if tr is None: return False, ('halts', vals)
            w, mv, nq = tr; tape[h] = w; h += mv; q = nq
            pl = parse_config(lhs) if isinstance(lhs, str) else lhs
            if (not pl.Linf and h < lo) or (not pl.Rinf and h >= hi):
                return False, ('leaves region', vals, step)
        if not found: return False, ('rhs not reached', vals)
    return True, None

if __name__ == '__main__':
    explore(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 200)
