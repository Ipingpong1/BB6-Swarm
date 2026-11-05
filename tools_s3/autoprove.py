#!/usr/bin/env python3
"""s3-counters automatic prover (UNTRUSTED; produces certificates for ccheck.py).

Symbolic simulation with
  * chain steps across symbolic blocks (shift rules),
  * loop acceleration: if the normalized tape structure recurs with constant exponent deltas, prove a
    one-iteration rule R1 (symbolic simulation), then the n-fold rule R* by induction, and apply R*,
  * automatic case splits when the head cell is undetermined or when R* needs a residue split,
  * closing a branch when the configuration is an instance of one of the given shapes.
"""
import sys, os, json, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ccheck as K
from ccheck import Expr, Config, Checker, CheckError, normalize, parse_config, mk_block
from symsim import unify

class Fail(Exception): pass
CONCRETE_OPS = 60000
ACCEL_CONCRETE = False

def norm(c):
    n = c.copy(); n.L = list(normalize(c.L, c.Linf)); n.R = list(normalize(c.R, c.Rinf)); return n

def group_literals(items, maxw=3):
    """prover-side: group runs of literal bits into constant-exponent blocks (for loop detection)."""
    out = []; lit = []
    def flush():
        i = 0
        while i < len(lit):
            best = None
            for L in range(1, maxw + 1):
                w = tuple(lit[i:i + L])
                if len(w) < L: break
                k = 1
                while tuple(lit[i + k * L:i + (k + 1) * L]) == w: k += 1
                if k >= 2 and (best is None or k * L > best[1] * len(best[0])): best = (w, k)
            if best:
                if out and out[-1][0] == 'r' and out[-1][1] == best[0]:
                    out[-1] = ('r', best[0], out[-1][2] + best[1])
                else: out.append(('r', best[0], Expr(best[1])))
                i += best[1] * len(best[0])
            else: out.append(('b', lit[i])); i += 1
        lit.clear()
    for it in items:
        if it[0] == 'b': lit.append(it[1])
        else:
            flush()
            if out and out[-1][0] == 'r' and out[-1][1] == it[1]: out[-1] = ('r', it[1], out[-1][2] + it[2])
            else: out.append(it)
    flush()
    return out

def signature(c):
    n = norm(c)
    n.L = group_literals(n.L); n.R = group_literals(n.R)
    kl = tuple(it if it[0] == 'b' else ('r', it[1]) for it in n.L)
    kr = tuple(it if it[0] == 'b' else ('r', it[1]) for it in n.R)
    exps = [it[2] for it in n.L + n.R if it[0] == 'r']
    return (n.q, n.d, n.Linf, n.Rinf, kl, kr), exps, n

def with_exps(n, exps):
    """config with same structure as normalized n but block exponents replaced."""
    c = n.copy(); it = iter(exps)
    def rep(items):
        out = []
        for x in items:
            if x[0] == 'r':
                e = next(it); out.extend(mk_block(x[1], e))
            else: out.append(x)
        return out
    c.L = rep(n.L); c.R = rep(n.R); return c

def emit(proof, ins):
    if ins[0] == 'steps' and proof and proof[-1][0] == 'steps': proof[-1] = ['steps', proof[-1][1] + ins[1]]
    else: proof.append(ins)

def estr(e): return repr(e)

class Prover:
    def __init__(self, machine, verbose=False):
        self.machine = machine; self.ck = Checker(machine); self.rules = []; self.nrule = 0
        self.verbose = verbose; self.shapes = []; self.budget = 200; self.rcache = {}
    def log(self, *a):
        if self.verbose: print(*a, file=sys.stderr)
    def add_rule(self, r):
        self.rules.append(r)
        lhs = parse_config(r['lhs']); rhs = parse_config(r['rhs'])
        self.ck.rules[r['name']] = (lhs, rhs, lhs.vars() | rhs.vars())
    # ------------------------------------------------------------------ core simulation
    def simulate(self, c, stop, maxops=3000, depth=0, ctx=None, accel=True, nsteps=0, hist0=None, ops0=0, turns0=0):
        """returns proof (list) from c; stop(c, nsteps) -> instruction list or None to close branch."""
        proof = []; hist = dict(hist0) if hist0 else {}; ops = ops0; turns = turns0; badsig = set()
        self._cur = (lambda: (hist, ops, turns))
        while True:
            r = stop(c, nsteps)
            if r is not None:
                proof.extend(r); return proof
            if ops > maxops: raise Fail('op limit at %r' % (c,))
            # loop detection
            sg, exps, n = signature(c)
            if accel and sg in hist and depth < 8 and self.budget > 0 and sg not in badsig and (c.vars() or ACCEL_CONCRETE):
                pi, pexps, pn, pops, pturns = hist[sg]
                deltas = [a - b for a, b in zip(exps, pexps)]
                if turns > pturns and all(d.is_const() for d in deltas) and any(d.c < 0 for d in deltas):
                    res = self.accelerate(c, pn, n, pexps, exps, [d.c for d in deltas], ops - pops, stop, maxops - ops, depth, nsteps, ctx)
                    if res is not None:
                        proof.extend(res); return proof
                    badsig.add(sg); hist = {}
            hist[sg] = (len(proof), exps, n, ops, turns)
            # periodic regrouping of literal runs into constant blocks (checker instruction 'regroup')
            if ops % (16 if c.vars() else 4) == 0 and ops > 0:
                nl = K.regroup(c.L); nr = K.regroup(c.R)
                if len(nl) < len(c.L) or len(nr) < len(c.R):
                    c.L, c.R = nl, nr; proof.append(['regroup'])
            # basic op
            side, inf = self.ck.facing(c)
            saved = c.copy(); kind = None
            try:
                if side and side[0][0] == 'r':
                    try:
                        st = self.ck.chain(c); kind = 'chain'
                    except CheckError:
                        c.L, c.R, c.q, c.d = saved.L, saved.R, saved.q, saved.d
                if kind is None:
                    st = self.ck.single_step(c); kind = 'steps'
            except CheckError as e:
                msg = str(e)
                c.L, c.R, c.q, c.d = saved.L, saved.R, saved.q, saved.d
                if 'undetermined' in msg:
                    var = self.split_var(c)
                    if var is None: raise Fail('cannot split: %s' % msg)
                    br = self.split_branches(c, var, 'lt', 1, stop, maxops - ops + ops, depth, nsteps, ctx, hist=hist, ops=ops, turns=turns)
                    proof.append(['split', var, 'lt', 1, br]); return proof
                raise Fail(msg + ' at %r' % (c,))
            # record what basic did
            if kind == 'chain': emit(proof, ['chain']); nsteps += st
            else: emit(proof, ['steps', 1]); nsteps += 1
            if c.d != saved.d: turns += 1
            ops += 1
    def was_chain(self, before, after):
        # chain keeps the state and direction and the facing side lost its first block entirely
        ck = Checker(self.machine); b = before.copy()
        try:
            ck.chain(b)
        except CheckError:
            return False
        return b.L == after.L and b.R == after.R and b.q == after.q and b.d == after.d
    def split_var(self, c):
        side, inf = self.ck.facing(c)
        for it in side:
            if it[0] == 'r':
                vs = sorted(it[2].vars())
                if vs: return vs[0]
            else: break
        vs = sorted(c.vars())
        return vs[0] if vs else None
    def split_branches(self, c, var, kind, k, stop, maxops, depth, nsteps, ctx, hist=None, ops=0, turns=0):
        subs = K.split_subs(var, kind, k, [None] * (k if kind == 'mod' else k + 1))
        out = []
        for s in subs:
            c2 = c.subst(s)
            stop2 = stop.rebind(s) if hasattr(stop, 'rebind') else stop
            h2 = None
            if hist:
                h2 = {}
                for sg, (pi, pexps, pn, pops, pturns) in hist.items():
                    h2[sg] = (pi, [e.subst(s) for e in pexps], pn, pops, pturns)
            # concrete branches get a larger budget (they are plain simulations)
            mo = maxops if c2.vars() else max(maxops, CONCRETE_OPS)
            out.append(self.simulate(c2, stop2, mo, depth + 1, ctx, nsteps=nsteps, hist0=h2, ops0=ops, turns0=turns))
        return out
    # ------------------------------------------------------------------ loop acceleration
    def accelerate(self, c, pn, n, pexps, exps, deltas, loopops, stop, maxops, depth, nsteps, ctx):
        dec = [i for i, d in enumerate(deltas) if d < 0]
        # margins
        for extra in (0, 1, 2):
            m = []
            for i, d in enumerate(deltas):
                base = pexps[i].c
                if d < 0: base = max(base, -d) + extra
                m.append(base)
            # blocks that are constant and unchanged by the loop stay constant (no variable)
            fixed = [deltas[i] == 0 and pexps[i].is_const() and exps[i].is_const() for i in range(len(deltas))]
            vs = [None if fixed[i] else 'x%d' % i for i in range(len(deltas))]
            def X(i, const, ncoef=0):
                t = {} if vs[i] is None else {vs[i]: 1}
                if ncoef: t['n'] = ncoef
                return Expr(const, t)
            lhs1 = with_exps(n, [X(i, m[i]) for i in range(len(deltas))])
            rhs1 = with_exps(n, [X(i, m[i] + deltas[i]) for i in range(len(deltas))])
            ckey = (repr(lhs1), tuple(deltas))
            if ckey in self.rcache:
                name2c = self.rcache[ckey]
                saved = c.copy()
                try:
                    return self.apply_star(c, n, exps, deltas, m, vs, name2c, stop, maxops, depth, nsteps, ctx)
                except Fail as e:
                    c.L, c.R, c.q, c.d = saved.L, saved.R, saved.q, saved.d
                    return None
            # prove R1 by simulation (fresh prover state for the inner run)
            name1 = 'R%d' % self.nrule
            inner_stop = EqStop(self.ck, rhs1); p1 = None
            for acc in ((False, True) if depth < 5 else (False,)):
                lim = (2 * loopops + 40) if not acc else max(200, 6 * loopops + 100)
                try:
                    p1 = self.simulate(lhs1.copy(), inner_stop, lim, depth + 1, ctx, accel=acc)
                    break
                except Fail as e:
                    self.budget -= 1
                    self.log('R1 fail (extra=%d, accel=%s): %s' % (extra, acc, str(e)[:200]))
            if p1 is None: continue
            self.nrule += 1
            r1 = {'name': name1, 'lhs': repr(lhs1), 'rhs': repr(rhs1), 'induction': None, 'proof': p1}
            # R*: n-fold
            name2 = 'R%d' % self.nrule; self.nrule += 1
            lhs2 = with_exps(n, [X(i, m[i] + deltas[i], -deltas[i]) if deltas[i] < 0 else X(i, m[i]) for i in range(len(deltas))])
            rhs2 = with_exps(n, [X(i, m[i] + deltas[i]) if deltas[i] < 0 else X(i, m[i], deltas[i]) for i in range(len(deltas))])
            s1 = {vs[i]: ('%s+%dn' % (vs[i], -deltas[i])) if deltas[i] < 0 else vs[i] for i in range(len(deltas)) if vs[i]}
            s2 = {vs[i]: vs[i] if deltas[i] <= 0 else '%s+%d' % (vs[i], deltas[i]) for i in range(len(deltas)) if vs[i]}
            s2['n'] = 'n'
            r2 = {'name': name2, 'lhs': repr(lhs2), 'rhs': repr(rhs2), 'induction': 'n', 'base': [],
                  'step': [['rule', name1, s1], ['ih', s2]]}
            # validate both rules locally with the checker before using them
            try:
                tmpck = Checker(self.machine); tmpck.rules = dict(self.ck.rules)
                cert = {'machine': self.machine, 'rules': self.rules + [r1, r2], 'shapes': [], 'start': {'proof': []}}
                K.check_rules_only(cert)
            except CheckError as e:
                self.log('rule check failed: %s' % e); self.nrule -= 2; continue
            self.add_rule(r1); self.add_rule(r2)
            self.rcache[ckey] = name2
            saved = c.copy()
            try:
                return self.apply_star(c, n, exps, deltas, m, vs, name2, stop, maxops, depth, nsteps, ctx)
            except Fail as e:
                # acceleration (or one of its case branches) could not be completed: give up on it
                c.L, c.R, c.q, c.d = saved.L, saved.R, saved.q, saved.d
                self.log('apply_star failed: %s' % str(e)[:150])
                return None
        return None
    def apply_star(self, c, n, exps, deltas, m, vs, name, stop, maxops, depth, nsteps, ctx, nsplit=0):
        """apply n-fold rule `name` at config c (normalized structure n, exponents exps), splitting cases
        as needed so that the iteration count is an affine expression (maximal number of iterations)."""
        def branch(kind_ins, subs):
            if nsplit > 8: return None
            brs = []
            for s in subs:
                c2 = c.subst(s); ex2 = [e.subst(s) for e in exps]
                r = self.apply_star(c2, n, ex2, deltas, m, vs, name, stop, maxops, depth, nsteps, ctx, nsplit + 1)
                if r is None:
                    r = self.simulate(c2, stop.rebind(s) if hasattr(stop, 'rebind') else stop, maxops, depth + 1, ctx, nsteps=nsteps)
                brs.append(r)
            return [kind_ins + [brs]]
        def subs_of(ins):
            return [s for s, _ in K.split_cases(ins + [[None] * 64], set().union(*[e.vars() for e in exps]) | c.vars())][:0] or None
        dec = [i for i, d in enumerate(deltas) if d < 0]
        bounds = []
        for i in dec:
            D = -deltas[i]; r0 = m[i] + deltas[i]; e = exps[i] - r0
            if e.is_const():
                if e.c < D: return None
                bounds.append(Expr(e.c // D)); continue
            vs_e = sorted(e.vars())
            if len(vs_e) != 1: return None
            a = vs_e[0]; k = e.t[a]
            if e.c < 0:
                t = (-e.c + k - 1) // k
                return branch(['split', a, 'lt', t], K.split_subs(a, 'lt', t, [None] * (t + 1)))
            if k % D:
                return branch(['split', a, 'mod', D], K.split_subs(a, 'mod', D, [None] * D))
            bounds.append(Expr(e.c // D, {a: k // D}))
        if not bounds: return None
        cur = bounds[0]
        for b in bounds[1:]:
            if (b - cur).valid(): continue
            if (cur - b).valid(): cur = b; continue
            # need a comparison split between cur and b
            P, Q = cur, b
            if P.is_const() or Q.is_const():
                if P.is_const(): P, Q = Q, P
                v = sorted(P.vars())[0]; kk = P.t[v]
                if len(P.vars()) != 1: return None
                t = max(0, (Q.c - P.c + kk - 1) // kk) if Q.is_const() else None
                if t is None or t == 0: return None
                return branch(['split', v, 'lt', t], K.split_subs(v, 'lt', t, [None] * (t + 1)))
            if len(P.vars()) != 1 or len(Q.vars()) != 1: return None
            u = sorted(P.vars())[0]; v = sorted(Q.vars())[0]; k1 = P.t[u]; k2 = Q.t[v]
            if u == v:
                if k1 == k2: return None
                # sign of (k1-k2)u + (P.c-Q.c) changes at threshold
                t = abs(Q.c - P.c) // abs(k1 - k2) + 1
                return branch(['split', u, 'lt', t], K.split_subs(u, 'lt', t, [None] * (t + 1)))
            if k1 != k2:
                L = k1 * k2 // __import__('math').gcd(k1, k2)
                if L // k1 > 1: return branch(['split', u, 'mod', L // k1], K.split_subs(u, 'mod', L // k1, [None] * (L // k1)))
                return branch(['split', v, 'mod', L // k2], K.split_subs(v, 'mod', L // k2, [None] * (L // k2)))
            kk = k1; z = 'z%d' % self.nfresh(); self_fresh = z
            Kc = -((P.c - Q.c) // kk)          # ceil((Q.c - P.c)/kk)
            if Kc >= 0: x, y, KK = u, v, Kc
            else: x, y, KK = v, u, -((Q.c - P.c) // kk)
            ins = ['split', x, 'ge', y, KK, z]
            X = Expr(0, {x: 1}); Y = Expr(0, {y: 1}); Z = Expr(0, {z: 1})
            subs = [{x: Y + KK + Z}] + [{x: Y + j} for j in range(KK)] + [{y: X + Z + 1}]
            return branch(ins, subs)
        nexp = cur
        if nexp.is_zero(): return None
        sig = {'n': nexp}
        for i, d in enumerate(deltas):
            if d < 0: x = exps[i] - (m[i] + d) - nexp.scale(-d)
            else: x = exps[i] - m[i]
            if not x.valid(): return None
            if vs[i] is None:
                if not x.is_zero(): return None
                continue
            sig[vs[i]] = x
        cc = c.copy()
        try:
            lhs, rhs, rv = self.ck.rules[name]
            self.ck.apply_rule(cc, lhs, rhs, sig)
        except CheckError as e:
            self.log('apply failed: %s' % e); return None
        c.L, c.R, c.q, c.d = cc.L, cc.R, cc.q, cc.d
        ins = ['rule', name, {k: estr(v) for k, v in sig.items()}]
        rest = self.simulate(c, stop, maxops, depth, ctx, nsteps=nsteps)
        return [ins] + rest
    def nfresh(self):
        self._fresh = getattr(self, '_fresh', 0) + 1
        return self._fresh

class EqStop:
    def __init__(self, ck, target): self.ck = ck; self.target = target
    def __call__(self, c, nsteps):
        return [] if self.ck.equal(c, self.target) else None
    def rebind(self, s): return EqStop(self.ck, self.target.subst(s))

class ShapeStop:
    def __init__(self, ck, shapes, minsteps=1): self.ck = ck; self.shapes = shapes; self.minsteps = minsteps
    def __call__(self, c, nsteps):
        if nsteps < self.minsteps: return None
        for name, sh in self.shapes:
            if (sh.q, sh.d) != (c.q, c.d): continue
            s = unify(c, sh)
            if s is None: continue
            t = sh.subst(s)
            if self.ck.equal(c, t):
                return [['goal', name, {k: estr(v) for k, v in s.items()}]]
        return None
    def rebind(self, s): return self

def prove_shapes(machine, shape_strs, verbose=False, maxops=4000, start_ops=200000):
    P = Prover(machine, verbose)
    shapes = [('S%d' % i, parse_config(s)) for i, s in enumerate(shape_strs)]
    out_shapes = []
    for name, sh in shapes:
        stop = ShapeStop(P.ck, shapes)
        try:
            pr = P.simulate(sh.copy(), stop, maxops)
        except Fail as e:
            return None, 'shape %s (%r) failed: %s' % (name, sh, str(e)[:500]), P
        out_shapes.append({'name': name, 'config': repr(sh), 'proof': pr})
    stop = ShapeStop(P.ck, shapes)
    try:
        sp = P.simulate(parse_config('0^inf A> 0^inf'), stop, start_ops)
    except Fail as e:
        return None, 'start failed: %s' % str(e)[:300], P
    cert = {'machine': machine, 'rules': P.rules, 'shapes': out_shapes, 'start': {'proof': sp}}
    return cert, 'ok', P

if __name__ == '__main__':
    m = sys.argv[1]; shapes = sys.argv[2:]
    cert, msg, P = prove_shapes(m, shapes, verbose=True)
    print(msg)
    if cert:
        print(json.dumps(cert)[:3000])
