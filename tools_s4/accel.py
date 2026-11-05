#!/usr/bin/env python3
"""
s4-acceleration: macro-machine / run-length-encoded accelerated TM simulator with
proven acceleration rules.

Design (own implementation; ideas from Marxen-Buntrock macro machines and
S. Ligocki's Proof_System in sligocki/busy-beaver, which I read but did not run):

 * Base TM: 2 symbols, states A..F, format "1RB1RF_1LC1LB_...", '---' = undefined (halt).
 * Macro machine with block size k: tape = blocks of k cells. Head sits between blocks
   and faces a direction. A macro transition (q, d, b) simulates the base TM inside block b,
   entered from the left (d=R) or right (d=L), until it leaves the block.
 * Tape = two stacks (left, right) of [symbol, count]; bottom of each = [0, INF].
 * Chain step: if (q,d,b) -> (b', q, d) (same state and direction) the whole run b^n is
   crossed at once, writing b'^n behind (valid for every n by induction on n).
 * Rules: when a local stripped configuration (state, dir, nearest R blocks on each side,
   counts abstracted to 1 / '+' / inf) repeats with the same loop delta, we try to PROVE a
   rule by symbolic simulation: counts >= 2 in the window become x_i + c_i (x_i >= 0), the
   macro machine is run symbolically for the same number of loops; reading beyond the window
   is a failure (so the rule is independent of the rest of the tape); a count can only be
   decremented when it is provably >= 1. If the final window has the same stripped shape and
   every count is x_i + c_i + d_i (constant d_i) we have a Diff rule valid for all x_i >= 0.
   Level-1 rules are tightened (min counts lowered to what the proof actually used).
 * Rule application: n = max number of applications keeping every count >= its minimum;
   counts += n*d, steps += sum over the n applications of the (polynomial) step formula.
   If no count decreases and the window does not depend on unbounded context, the rule
   applies forever -> INFINITE (reported as a lead, separate certificate needed).
 * Recursive (level>=2) rules: the symbolic simulator may itself apply already-proven rules
   to symbolic configurations when the number of applications is an affine expression.
"""
import sys, math, time
sys.set_int_max_str_digits(0)

def numstr(n):
    if n == INF: return 'inf'
    if n < 10**30: return str(n)
    b = n.bit_length()
    if b < 200000:
        s = str(n)
        return '%s.%se%d' % (s[0], s[1:4], len(s) - 1)
    return '~2^%d' % b
from fractions import Fraction

INF = math.inf
L, R = 0, 1

# ---------------------------------------------------------------- base TM

def parse_tm(s):
    rows = s.strip().split('_')
    tm = []
    for row in rows:
        tr = []
        for i in range(0, len(row), 3):
            t = row[i:i+3]
            if t[2] in '-Z' or t[0] == '-':
                tr.append(None)
            else:
                tr.append((int(t[0]), R if t[1] == 'R' else L, ord(t[2]) - 65))
        tm.append(tr)
    return tm

# ---------------------------------------------------------------- affine / poly

class Aff:
    """const + sum coeff*var, vars are ints (ids). Immutable-ish."""
    __slots__ = ('c', 't')
    def __init__(self, c=0, t=None):
        self.c = c
        self.t = t if t is not None else {}
    @staticmethod
    def var(v, c=0):
        return Aff(c, {v: 1})
    def __add__(self, o):
        if isinstance(o, Aff):
            t = dict(self.t)
            for v, a in o.t.items():
                na = t.get(v, 0) + a
                if na: t[v] = na
                else: t.pop(v, None)
            return Aff(self.c + o.c, t)
        return Aff(self.c + o, dict(self.t))
    __radd__ = __add__
    def __sub__(self, o):
        return self + (o * -1 if isinstance(o, Aff) else -o)
    def __mul__(self, k):
        assert not isinstance(k, Aff)
        if k == 0: return Aff(0, {})
        return Aff(self.c * k, {v: a * k for v, a in self.t.items()})
    __rmul__ = __mul__
    def is_const(self):
        return not self.t
    def nonneg_coeffs(self):
        return all(a > 0 for a in self.t.values())
    def always_ge(self, m):
        return self.nonneg_coeffs() and self.c >= m
    def eval(self, env):
        return self.c + sum(a * env[v] for v, a in self.t.items())
    def subst(self, sub):
        """sub: var -> Aff or int"""
        r = Aff(self.c, {})
        for v, a in self.t.items():
            if v in sub:
                r = r + sub[v] * a
            else:
                r = r + Aff(0, {v: a})
        return r
    def __repr__(self):
        s = ' + '.join(('%s*x%d' % (a, v) if a != 1 else 'x%d' % v) for v, a in sorted(self.t.items()))
        if self.c or not s:
            s = (s + ' + ' if s else '') + str(self.c)
        return s
    def key(self):
        return (self.c, tuple(sorted(self.t.items())))


def to_aff(x):
    return x if isinstance(x, Aff) else Aff(x, {})


class Poly:
    """Polynomial with Fraction coefficients. monomial = tuple(sorted((var, pow)))"""
    __slots__ = ('m', '_if')
    def __init__(self, m=None):
        self.m = m if m is not None else {}
        self._if = None
    @staticmethod
    def const(c):
        return Poly({(): Fraction(c)} if c else {})
    @staticmethod
    def from_aff(a):
        a = to_aff(a)
        m = {}
        if a.c: m[()] = Fraction(a.c)
        for v, k in a.t.items():
            m[((v, 1),)] = Fraction(k)
        return Poly(m)
    def __add__(self, o):
        if not isinstance(o, Poly): o = Poly.from_aff(o)
        m = dict(self.m)
        for k, v in o.m.items():
            nv = m.get(k, 0) + v
            if nv: m[k] = nv
            else: m.pop(k, None)
        return Poly(m)
    __radd__ = __add__
    def __mul__(self, o):
        if not isinstance(o, Poly):
            if isinstance(o, Aff): o = Poly.from_aff(o)
            else:
                if o == 0: return Poly()
                return Poly({k: v * o for k, v in self.m.items()})
        m = {}
        for k1, v1 in self.m.items():
            for k2, v2 in o.m.items():
                d = dict(k1)
                for var, p in k2:
                    d[var] = d.get(var, 0) + p
                k = tuple(sorted(d.items()))
                nv = m.get(k, 0) + v1 * v2
                if nv: m[k] = nv
                else: m.pop(k, None)
        return Poly(m)
    __rmul__ = __mul__
    def pow(self, e):
        r = Poly.const(1)
        for _ in range(e): r = r * self
        return r
    def subst(self, sub):
        """sub: var -> Poly/Aff/int"""
        r = Poly()
        for k, c in self.m.items():
            term = Poly.const(c)
            for var, p in k:
                if var in sub:
                    s = sub[var]
                    if not isinstance(s, Poly): s = Poly.from_aff(to_aff(s))
                    term = term * s.pow(p)
                else:
                    term = term * Poly({((var, p),): Fraction(1)})
            r = r + term
        return r
    def eval(self, env):
        tot = Fraction(0)
        for k, c in self.m.items():
            t = c
            for var, p in k:
                t *= env[var] ** p
            tot += t
        return tot
    def int_form(self):
        f = self._if
        if f is None:
            D = 1
            for c in self.m.values():
                D = D * c.denominator // math.gcd(D, c.denominator)
            terms = [(int(c * D), k) for k, c in self.m.items()]
            f = (D, terms)
            self._if = f
        return f
    def eval_int(self, env):
        D, terms = self.int_form()
        tot = 0
        for c, k in terms:
            t = c
            for var, p in k:
                t *= env[var] ** p if p != 1 else env[var]
            tot += t
        q, r = divmod(tot, D)
        assert r == 0
        return q
    def degree_in(self, var):
        d = 0
        for k in self.m:
            for v, p in k:
                if v == var: d = max(d, p)
        return d
    def __repr__(self):
        if not self.m: return '0'
        parts = []
        for k, c in sorted(self.m.items()):
            mon = '*'.join(('x%d' % v if p == 1 else 'x%d^%d' % (v, p)) for v, p in k)
            parts.append(str(c) + ('*' + mon if mon else ''))
        return ' + '.join(parts)

# Faulhaber: sum_{k=0}^{n-1} k^j as polynomial in n (list of Fraction coeffs, index = power)
_FAUL = {}
def faulhaber(j):
    if j in _FAUL: return _FAUL[j]
    # Use recurrence via binomial: sum_{k=0}^{n-1} k^j = (1/(j+1)) sum_{i=0}^{j} C(j+1,i) B_i n^{j+1-i}
    B = bernoulli(j)
    coeffs = [Fraction(0)] * (j + 2)
    for i in range(j + 1):
        coeffs[j + 1 - i] += Fraction(math.comb(j + 1, i)) * B[i] / (j + 1)
    _FAUL[j] = coeffs
    return coeffs

_BERN = [Fraction(1)]
def bernoulli(n):
    # B_1 = -1/2 convention (sum_{k=0}^{n-1})
    while len(_BERN) <= n:
        m = len(_BERN)
        s = Fraction(0)
        for k in range(m):
            s += Fraction(math.comb(m + 1, k)) * _BERN[k]
        _BERN.append(-s / (m + 1))
    return _BERN[:n + 1]

def poly_sum_over(P, kvar, n):
    """sum_{kvar=0}^{n-1} P, n is Poly/Aff/int. Returns Poly."""
    if not isinstance(n, Poly): n = Poly.from_aff(to_aff(n))
    # group P by power of kvar
    groups = {}
    for k, c in P.m.items():
        p = 0; rest = []
        for v, e in k:
            if v == kvar: p = e
            else: rest.append((v, e))
        groups.setdefault(p, Poly())
        groups[p] = groups[p] + Poly({tuple(rest): c})
    res = Poly()
    for p, coefP in groups.items():
        fc = faulhaber(p)
        S = Poly()
        npow = Poly.const(1)
        for i, c in enumerate(fc):
            if i > 0: npow = npow * n
            if c: S = S + npow * c
        res = res + coefP * S
    return res

def int_sum_steps(P, env_start, diffs, n):
    """Concrete: sum_{k=0}^{n-1} P(env_start + k*diffs). P poly over rule vars."""
    if n == 0: return 0
    # substitute var -> start + k*d, as poly in single var K
    K = -1
    sub = {}
    for v in env_start:
        sub[v] = Poly({(): Fraction(env_start[v])} if env_start[v] else {}) + Poly({((K, 1),): Fraction(diffs.get(v, 0))} if diffs.get(v, 0) else {})
    Q = P.subst(sub)
    # Q is poly in K only
    tot = Fraction(0)
    for k, c in Q.m.items():
        p = k[0][1] if k else 0
        fc = faulhaber(p)
        s = sum(cf * n ** i for i, cf in enumerate(fc))
        tot += c * s
    assert tot.denominator == 1, tot
    return int(tot)

# ---------------------------------------------------------------- macro machine

class Macro:
    def __init__(self, tm, k):
        self.tm = tm
        self.k = k
        self.ns = len(tm)
        self.cache = {}
        self.bound = 2 * k * self.ns * (1 << k) + 10

    def trans(self, q, d, b):
        key = (q, d, b)
        r = self.cache.get(key)
        if r is not None: return r
        k = self.k
        cells = [(b >> i) & 1 for i in range(k)]
        p = 0 if d == R else k - 1
        steps = 0
        tm = self.tm
        while 0 <= p < k:
            t = tm[q][cells[p]]
            steps += 1
            if t is None:
                # halt: the undefined transition counts as a step; write 1 (convention)
                cells[p] = 1
                nb = sum(c << i for i, c in enumerate(cells))
                r = ('HALT', nb, q, p, steps)
                self.cache[key] = r
                return r
            w, mv, nq = t
            cells[p] = w
            p += 1 if mv == R else -1
            q = nq
            if steps > self.bound:
                r = ('LOOP',)
                self.cache[key] = r
                return r
        nb = sum(c << i for i, c in enumerate(cells))
        r = (nb, q, R if p == k else L, steps)
        self.cache[key] = r
        return r

    def sym_str(self, b):
        return ''.join(str((b >> i) & 1) for i in range(self.k))

# ---------------------------------------------------------------- rules

class Rule:
    """Diff rule on a local window.
    state q, dir d; win[side] = list of (sym, kind, val) nearest-first, where
      kind 'c' = fixed count val (int or INF), kind 'v' = variable block with var id val.
    mins[var] = minimum count; diffs[var] = constant change; steps = Poly over vars
    (var value = actual count - min, i.e. rule vars are offsets).
    """
    def __init__(self, q, d, win, mins, diffs, steps, loops, level, name):
        self.q, self.d, self.win = q, d, win
        self.mins, self.diffs, self.steps = mins, diffs, steps
        self.loops, self.level, self.name = loops, level, name
        self.uses = 0
        self.dec = [v for v, dd in diffs.items() if dd < 0]
        self.infinite = not self.dec
        self.width = (len(win[0]), len(win[1]))

    def describe(self, mac):
        def blk(b):
            sym, kind, val = b
            s = mac.sym_str(sym)
            if kind == 'c':
                return '%s^%s' % (s, 'inf' if val == INF else val)
            return '%s^(x%d+%d)' % (s, val, self.mins[val])
        left = ' '.join(blk(b) for b in reversed(self.win[0]))
        right = ' '.join(blk(b) for b in self.win[1])
        st = chr(65 + self.q)
        head = ('<%s' % st) if self.d == L else ('%s>' % st)
        diffs = ', '.join('x%d%+d' % (v, dd) for v, dd in sorted(self.diffs.items()))
        return 'Rule %s (level %d, %d loops): %s %s %s  ::  %s  steps=%s' % (
            self.name, self.level, self.loops, left, head, right, diffs or '(none)', self.steps)


class GRule:
    """General (residue) rule: start window var blocks have count m*y + c (y >= 0),
    end window counts are affine in the y's. Applied once per loop."""
    def __init__(self, q, d, win, mods, endwin, steps, loops, level, name, script):
        self.q, self.d, self.win, self.mods, self.endwin = q, d, win, mods, endwin
        self.steps, self.loops, self.level, self.name, self.script = steps, loops, level, name, script
        self.uses = 0
        self.general = True
        self.selfloop = self.check_selfloop()

    def check_selfloop(self):
        """True if, for every y >= 0, the end window again matches the start window (same symbols,
        fixed counts equal, each var count of the form m*y' + c with y' >= 0 affine): then the rule
        applies forever (NONHALT)."""
        for side in (L, R):
            if len(self.win[side]) != len(self.endwin[side]): return False
            for (s1, k1, v1), (s2, k2, v2) in zip(self.win[side], self.endwin[side]):
                if s1 != s2: return False
                if k1 == 'c':
                    if k2 != 'c' or v1 != v2: return False
                else:
                    m, c = self.mods[v1]
                    e = to_aff(v2) if k2 == 'e' else Aff(v2)
                    e = e - c
                    if e.c < 0 or e.c % m: return False
                    if any(a < 0 or a % m for a in e.t.values()): return False
        return True

    def describe(self, mac):
        def sb(b):
            sym, kind, val = b
            s = mac.sym_str(sym)
            if kind == 'c': return '%s^%s' % (s, 'inf' if val == INF else val)
            m, c = self.mods[val]
            return '%s^(%s*y%d+%d)' % (s, m, val, c) if m != 1 else '%s^(y%d+%d)' % (s, val, c)
        def eb(b):
            sym, kind, val = b
            s = mac.sym_str(sym)
            if kind == 'c': return '%s^%s' % (s, 'inf' if val == INF else val)
            return '%s^(%s)' % (s, repr(val).replace('x', 'y'))
        st = chr(65 + self.q)
        head = ('<%s' % st) if self.d == L else ('%s>' % st)
        a = ' '.join(sb(b) for b in reversed(self.win[0])) + ' ' + head + ' ' + ' '.join(sb(b) for b in self.win[1])
        e = ' '.join(eb(b) for b in reversed(self.endwin[0])) + ' ' + head + ' ' + ' '.join(eb(b) for b in self.endwin[1])
        return 'GRule %s (level %d, %d loops): %s  -->  %s' % (self.name, self.level, self.loops, a, e)


def strip_blk(b):
    c = b[1]
    if c == 1: return (b[0], 1)
    if c == INF: return (b[0], -1)
    return (b[0], 0)

def strip_sym(b):
    c = b[1]
    if isinstance(c, Aff):
        return (b[0], 0)
    if c == 1: return (b[0], 1)
    if c == INF: return (b[0], -1)
    return (b[0], 0)

# ---------------------------------------------------------------- simulator

class ProofFail(Exception):
    pass

class Sim:
    RADII = (1, 2, 3, 4, 6, 8, 12)

    def __init__(self, tm, k, recursive=True, max_level=4, verbose=False):
        self.tm = tm
        self.mac = Macro(tm, k)
        self.k = k
        self.left = [[0, INF]]
        self.right = [[0, INF]]
        self.q = 0
        self.d = R
        self.steps = 0
        self.loops = 0
        self.status = 'RUNNING'
        self.rules = {}
        self.shapes = []
        self.grules = {}
        self.gshapes = []
        self.gfails = {}
        self.general = True
        self.gen_time = 0.0
        self.run_elapsed = 0.0
        self._modfail = None
        self.rule_list = []
        self.past = {}
        self.recursive = recursive
        self.max_level = max_level
        self.verbose = verbose
        self.nvar = 0
        self.failed_proofs = 0
        self.rule_apps = 0
        self.halt_info = None
        from array import array
        self.log_loop = array('q')   # loop index at which a rule was applied
        self.log_rule = array('l')   # index of that rule in rule_list
        self.fails = {}
        self.keep_log = True

    # ---- concrete tape ops
    @staticmethod
    def push(stack, sym, n):
        top = stack[-1]
        if top[0] == sym:
            top[1] += n
        else:
            stack.append([sym, n])

    def step(self):
        """One macro step (with chain). Returns False if stopped."""
        if self.d == R:
            rd, wr = self.right, self.left
        else:
            rd, wr = self.left, self.right
        top = rd[-1]
        tr = self.mac.trans(self.q, self.d, top[0])
        self.loops += 1
        if tr[0] == 'HALT':
            _, nb, q, p, s = tr
            self.steps += s
            self.status = 'HALT'
            self.halt_info = (nb, q, p)
            # finalize tape: replace one copy of top by nb
            if top[1] != INF and top[1] == 1:
                rd.pop()
            elif top[1] != INF:
                top[1] -= 1
            rd.append([nb, 1])
            return False
        if tr[0] == 'LOOP':
            self.status = 'INF_INBLOCK'
            return False
        nb, nq, nd, s = tr
        if nq == self.q and nd == self.d:
            n = top[1]
            if n == INF:
                self.status = 'INF_SWEEP'
                return False
            rd.pop()
            self.push(wr, nb, n)
            self.steps += n * s
        else:
            if top[1] != INF:
                if top[1] == 1: rd.pop()
                else: top[1] -= 1
            if nd == self.d:
                self.push(wr, nb, 1)
            else:
                self.push(rd, nb, 1)
            self.q, self.d = nq, nd
            self.steps += s
        return True

    def keys(self):
        q, d = self.q, self.d
        lf, rt = self.left, self.right
        res = []
        nl, nr = len(lf), len(rt)
        for r in self.RADII:
            kl = tuple(strip_blk(lf[-i]) for i in range(1, min(r, nl) + 1))
            kr = tuple(strip_blk(rt[-i]) for i in range(1, min(r, nr) + 1))
            res.append((r, (q, d, kl, kr)))
            if nl <= r and nr <= r:
                break
        return res

    def window_counts(self, r):
        lf, rt = self.left, self.right
        return (tuple(lf[-i][1] for i in range(1, min(r, len(lf)) + 1)),
                tuple(rt[-i][1] for i in range(1, min(r, len(rt)) + 1)))

    @staticmethod
    def count_diff(a, b):
        if len(a[0]) != len(b[0]) or len(a[1]) != len(b[1]): return None
        out = []
        for x, y in zip(a[0] + a[1], b[0] + b[1]):
            if isinstance(x, list): x = x[1]
            if isinstance(y, list): y = y[1]
            if x == INF or y == INF:
                if x != y: return None
                out.append(0)
            else:
                out.append(y - x)
        return tuple(out)

    def try_grules(self, sl, sr, RMAX):
        lf, rt = self.left, self.right
        nl, nr = len(lf), len(rt)
        q, d = self.q, self.d
        for a, b in self.gshapes:
            if a > nl or b > nr: continue
            if a <= RMAX and b <= RMAX:
                key = (q, d, tuple(sl[:a]), tuple(sr[:b]))
            else:
                key = (q, d, tuple(strip_blk(lf[-i]) for i in range(1, a + 1)),
                       tuple(strip_blk(rt[-i]) for i in range(1, b + 1)))
            lst = self.grules.get(key)
            if not lst: continue
            for g in lst:
                env = self.gmatch(g)
                if env is not None:
                    return g, env
        return None, None

    def gmatch(self, g):
        env = {}
        for side, stack in ((L, self.left), (R, self.right)):
            for i, (sym, kind, val) in enumerate(g.win[side]):
                b = stack[-1 - i]
                if b[0] != sym: return None
                if kind == 'c':
                    if b[1] != val: return None
                else:
                    if b[1] == INF: return None
                    m, c = g.mods[val]
                    n = b[1] - c
                    if n < 0 or n % m: return None
                    env[val] = n // m
        return env

    def gapply(self, g, env):
        st = g.steps.eval_int(env)
        for side, stack in ((L, self.left), (R, self.right)):
            del stack[len(stack) - len(g.win[side]):]
            for sym, kind, val in reversed(g.endwin[side]):
                cnt = val if kind == 'c' else val.eval(env)
                if cnt == 0: continue
                assert cnt > 0
                if stack and stack[-1][0] == sym:
                    stack[-1][1] += cnt
                else:
                    stack.append([sym, cnt])
        if self.keep_log:
            self.log_loop.append(self.loops); self.log_rule.append(g.idx)
        self.steps += int(st)
        self.loops += 1
        self.rule_apps += 1
        g.uses += 1

    def prove_general(self, r, key, delta):
        """Try residue-generalised proofs for the current window."""
        q0, d0 = self.q, self.d
        base = [[], []]
        counts = {}
        for side, stack in ((L, self.left), (R, self.right)):
            n = min(r, len(stack))
            for i in range(n):
                b = stack[-1 - i]
                if b[1] == 1 or b[1] == INF:
                    base[side].append((b[0], 'c', b[1]))
                else:
                    v = self.new_var()
                    counts[v] = b[1]
                    base[side].append((b[0], 'v', v))
        if not counts:
            return None
        mods = {v: 1 for v in counts}
        consts = {v: (counts[v] % 1) or 1 for v in counts}
        for it in range(12):
            mc = {v: (mods[v], consts[v]) for v in counts}
            self._modfail = None
            try:
                g = self.attempt_general(q0, d0, base, mc, delta)
            except ProofFail as e:
                g = None
                changed = False
                if len(e.args) > 1:
                    for v in e.args[1]:
                        if v in consts and consts[v] + mods[v] <= counts[v]:
                            # raise the constant (stay in the same residue class as the concrete count)
                            nc = consts[v] + mods[v] * max(1, (consts[v] // mods[v]))
                            if nc > counts[v]: nc = counts[v]
                            consts[v] = nc; changed = True
                if self._modfail is not None:
                    vs, dd = self._modfail
                    for v in vs:
                        if v in mods and mods[v] % dd:
                            mods[v] = mods[v] * dd // math.gcd(mods[v], dd)
                            consts[v] = counts[v] % mods[v] or mods[v]
                            changed = True
                if changed:
                    continue
                return None
            if g is None:
                if self._modfail is not None:
                    vs, dd = self._modfail
                    changed = False
                    for v in vs:
                        if v in mods and mods[v] % dd:
                            mods[v] = mods[v] * dd // math.gcd(mods[v], dd)
                            consts[v] = counts[v] % mods[v] or mods[v]
                            changed = True
                    if changed: continue
                return None
            # check it matches the current configuration (it must, by construction)
            g.name = 'G%d' % (len(self.rule_list) + 1)
            self.add_grule(g)
            return g
        return None

    def add_grule(self, g):
        sig = (g.q, g.d, g.win[0], g.win[1], tuple(sorted(g.mods.items())),
               tuple((s, k, v.key() if isinstance(v, Aff) else v) for s, k, v in g.endwin[0]),
               tuple((s, k, v.key() if isinstance(v, Aff) else v) for s, k, v in g.endwin[1]))
        # variable ids differ between proofs; compare up to renaming by position
        def canon(g):
            ren = {}
            for side in (L, R):
                for s, k, v in g.win[side]:
                    if k == 'v': ren[v] = len(ren)
            w = tuple(tuple((s, k, ren[v] if k == 'v' else v) for s, k, v in g.win[side]) for side in (L, R))
            mods = tuple(sorted((ren[v], mc) for v, mc in g.mods.items()))
            ew = tuple(tuple((s, k, (v.c, tuple(sorted((ren[x], a) for x, a in v.t.items()))) if k == 'e' else v)
                             for s, k, v in g.endwin[side]) for side in (L, R))
            return (g.q, g.d, w, mods, ew)
        cg = canon(g)
        if not hasattr(self, '_gsigs'): self._gsigs = set()
        if cg in self._gsigs:
            return
        self._gsigs.add(cg)
        rkey = (g.q, g.d, tuple(strip_blk([s, val if kind == 'c' else 2]) for s, kind, val in g.win[0]),
                tuple(strip_blk([s, val if kind == 'c' else 2]) for s, kind, val in g.win[1]))
        self.grules.setdefault(rkey, []).append(g)
        shp = (len(g.win[0]), len(g.win[1]))
        if shp not in self.gshapes:
            self.gshapes.append(shp)
            self.gshapes.sort(key=lambda s: -(s[0] + s[1]))
        g.idx = len(self.rule_list)
        self.rule_list.append(g)

    def attempt_general(self, q0, d0, win, mc, delta):
        symstack = [[], []]
        for side in (L, R):
            symstack[side] = [[sym, Aff(mc[val][1], {val: mc[val][0]}) if kind == 'v' else val]
                              for sym, kind, val in reversed(win[side])]
        sc = {v: mc[v][1] for v in mc}
        q1, d1, stacks, steps, minc, notight, level, untouched = self.sym_run(q0, d0, symstack, delta, sc)
        script = list(self._last_script)
        if (q1, d1) != (q0, d0):
            return None
        win = [list(win[0]), list(win[1])]
        for side in (L, R):
            u = untouched[side]
            if u > 0:
                win[side] = win[side][:len(win[side]) - u]
                stacks[side] = stacks[side][u:]
        used = set(v for side in (L, R) for (_, kind, v) in win[side] if kind == 'v')
        endwin = [[], []]
        for side in (L, R):
            st = stacks[side]
            w = win[side]
            if len(st) != len(w):
                return None
            for i, (sym, kind, val) in enumerate(w):
                b = st[-1 - i]
                if b[0] != sym:
                    return None
                c = b[1]
                if kind == 'c':
                    if isinstance(c, Aff) or (c == INF) != (val == INF) or (c == 1) != (val == 1):
                        return None
                    endwin[side].append((sym, 'c', c))
                else:
                    ca = to_aff(c) if c != INF else None
                    if ca is None: return None
                    if not ca.always_ge(0) and not (ca.is_const() and ca.c >= 0):
                        return None
                    if not set(ca.t) <= used: return None
                    endwin[side].append((sym, 'e', ca))
        for mon in steps.m:
            for (var, p) in mon:
                if var not in used:
                    return None
        mods = {v: mc[v] for v in used}
        # reject rules that are plain diff rules (handled better by Diff rules)
        diffform = all(m == 1 for (m, c) in mods.values())
        for side in (L, R):
            for (sym, kind, val), (s2, k2, v2) in zip(win[side], endwin[side]):
                if kind == 'v':
                    if not (len(v2.t) == 1 and v2.t.get(val) == mods[val][0]):
                        diffform = False
        if diffform:
            return None
        g = GRule(q0, d0, [tuple(win[0]), tuple(win[1])], mods, [tuple(endwin[0]), tuple(endwin[1])],
                  steps, delta, level, '?', script)
        return g

    # ---- rule matching (concrete)
    def match_concrete(self, rule):
        """Return env (var -> offset value) or None."""
        env = {}
        for side, stack in ((L, self.left), (R, self.right)):
            win = rule.win[side]
            if len(win) > len(stack): return None
            for i, (sym, kind, val) in enumerate(win):
                b = stack[-1 - i]
                if b[0] != sym: return None
                if kind == 'c':
                    if b[1] != val: return None
                else:
                    if b[1] == INF: return None
                    m = rule.mins[val]
                    if b[1] < m: return None
                    env[val] = b[1] - m
        return env

    def apply_concrete(self, rule, env):
        if rule.infinite:
            self.status = 'INF_RULE'
            self.inf_rule = rule
            return False
        n = None
        for v in rule.dec:
            dd = -rule.diffs[v]
            nv = env[v] // dd + 1
            if n is None or nv < n: n = nv
        # steps: precomputed sum polynomial S(vars, N) = sum_{k<N} P(vars + k*diffs)
        sp = getattr(rule, 'sumpoly', None)
        if sp is None:
            K = -11; NV = -12
            sub = {v: Poly.from_aff(Aff.var(v)) + (Poly({((K, 1),): Fraction(dd)}) if dd else Poly())
                   for v, dd in rule.diffs.items()}
            sp = poly_sum_over(rule.steps.subst(sub), K, Poly({((NV, 1),): Fraction(1)}))
            rule.sumpoly = sp
        env2 = dict(env); env2[-12] = n
        st = sp.eval_int(env2)
        # rewrite window
        for side, stack in ((L, self.left), (R, self.right)):
            win = rule.win[side]
            del stack[len(stack) - len(win):]
            for sym, kind, val in reversed(win):
                if kind == 'c':
                    cnt = val
                else:
                    cnt = rule.mins[val] + env[val] + n * rule.diffs.get(val, 0)
                if cnt == 0: continue
                if stack and stack[-1][0] == sym:
                    stack[-1][1] += cnt
                else:
                    stack.append([sym, cnt])
        if self.keep_log:
            self.log_loop.append(self.loops); self.log_rule.append(rule.idx)
        self.steps += st
        self.loops += 1
        self.rule_apps += 1
        rule.uses += 1
        return True

    def try_rules(self, keys):
        lf, rt = self.left, self.right
        nl, nr = len(lf), len(rt)
        q, d = self.q, self.d
        rules = self.rules
        for a, b in self.shapes:
            if a > nl or b > nr: continue
            key = (q, d, tuple(strip_blk(lf[-i]) for i in range(1, a + 1)),
                   tuple(strip_blk(rt[-i]) for i in range(1, b + 1)))
            rule = rules.get(key)
            if rule is not None:
                env = self.match_concrete(rule)
                if env is not None:
                    return rule, env
        return None, None

    # ---- main loop
    def run(self, max_loops=10**12, time_limit=10.0, max_steps=None):
        t0 = time.process_time()
        run_base = self.run_elapsed   # CPU time used by earlier run() calls
        check = 0
        hl = []; hr = []
        hbase = self.loops
        RADII = self.RADII
        RMAX = RADII[-1]
        past = self.past
        rules = self.rules
        while self.status == 'RUNNING':
            lf = self.left; rt = self.right
            nl = len(lf); nr = len(rt)
            q = self.q; d = self.d
            lb = lf[:-RMAX - 1:-1]; rb = rt[:-RMAX - 1:-1]
            sl = [(b[0], 1 if b[1] == 1 else (-1 if b[1] == INF else 0)) for b in lb]
            sr = [(b[0], 1 if b[1] == 1 else (-1 if b[1] == INF else 0)) for b in rb]
            # try proven rules
            rule = None
            for a, b in self.shapes:
                if a > nl or b > nr: continue
                if a <= RMAX and b <= RMAX:
                    key = (q, d, tuple(sl[:a]), tuple(sr[:b]))
                else:
                    key = (q, d, tuple(strip_blk(lf[-i]) for i in range(1, a + 1)),
                           tuple(strip_blk(rt[-i]) for i in range(1, b + 1)))
                rl = rules.get(key)
                if rl is not None:
                    env = self.match_concrete(rl)
                    if env is not None:
                        rule = rl
                        break
            g = None
            if rule is None and self.gshapes:
                g, genv = self.try_grules(sl, sr, RMAX)
            if rule is not None:
                hl.append(nl - len(rule.win[L])); hr.append(nr - len(rule.win[R]))
            elif g is not None:
                hl.append(nl - len(g.win[L])); hr.append(nr - len(g.win[R]))
            else:
                hl.append(nl); hr.append(nr)
            nrules_before = len(self.rule_list)
            # log for rule detection
            loops = self.loops
            for r in RADII:
                key = (q, d, tuple(sl[:r]), tuple(sr[:r]))
                pc = past.get(key)
                if pc is None:
                    past[key] = [loops, None, lb[:r], rb[:r], None]
                else:
                    delta = loops - pc[0]
                    if pc[1] != delta:
                        pc[0] = loops; pc[1] = delta; pc[2] = lb[:r]; pc[3] = rb[:r]; pc[4] = None
                    else:
                        cl = [b[1] for b in lb[:r]]; cr = [b[1] for b in rb[:r]]
                        dv = self.count_diff((tuple(pc[2]), tuple(pc[3])), (tuple(cl), tuple(cr)))
                        old = pc[4]
                        t0l = pc[0]
                        pc[0] = loops; pc[2] = cl; pc[3] = cr; pc[4] = dv
                        if self.general and rule is None and g is None and dv is not None and old is not None and old != dv and len(old) == len(dv):
                            gk = (r, key, delta)
                            if self.gfails.get(gk, 0) < 2 and self.gen_time < 0.15 * (run_base + time.process_time() - t0) + 0.3:
                                i0 = t0l - hbase
                                if i0 >= 0:
                                    dl = nl - min(hl[i0:]) + 1
                                    dr = nr - min(hr[i0:]) + 1
                                    if not ((dl > r and nl > r) or (dr > r and nr > r)):
                                        tg = time.process_time()
                                        g = self.prove_general(r, key, delta)
                                        self.gen_time += time.process_time() - tg
                                        check += 500
                                        if g is not None:
                                            past.clear()
                                            break
                                        self.gfails[gk] = self.gfails.get(gk, 0) + 1
                        if dv is not None and old == dv:
                            fk = (r, key, delta)
                            if self.fails.get(fk, 0) < 2:
                                i0 = t0l - hbase
                                if i0 >= 0:
                                    dl = nl - min(hl[i0:]) + 1
                                    dr = nr - min(hr[i0:]) + 1
                                    if not ((dl > r and nl > r) or (dr > r and nr > r)):
                                        newrule = self.prove(r, key, delta)
                                        check += 100
                                        if newrule is not None:
                                            break
                                        self.fails[fk] = self.fails.get(fk, 0) + 1
                if nl <= r and nr <= r:
                    break
            if self.status != 'RUNNING':
                break
            if len(self.rule_list) != nrules_before:
                # a new rule was proven at this configuration: re-dispatch
                hl.pop(); hr.pop()
                continue
            if rule is not None:
                if not self.apply_concrete(rule, env):
                    break
                if not self.recursive:
                    past.clear()
            elif g is not None:
                if g.selfloop:
                    self.status = 'INF_GRULE'
                    self.inf_rule = g
                    break
                self.gapply(g, genv)
            elif not self.step():
                break
            check += 1
            if check >= 2000:
                check = 0
                if time.process_time() - t0 > time_limit: break
                if self.loops > max_loops: break
                if max_steps is not None and self.steps > max_steps: break
                if len(past) > 200000 or len(hl) > 400000:
                    past.clear()
                    hl = []; hr = []
                    hbase = self.loops
        self.run_elapsed += time.process_time() - t0
        return self.status

    # ---- proving
    def new_var(self):
        self.nvar += 1
        return self.nvar

    def prove(self, r, key, delta):
        fixed = set()
        for attempt in range(4):
            res = self.prove1(r, key, delta, fixed)
            if isinstance(res, set):
                if not res: return None
                fixed |= res
                continue
            return res
        return None

    def prove1(self, r, key, delta, fixed_pos):
        q0, d0 = self.q, self.d
        # build symbolic window from the concrete configuration
        win = [[], []]
        start_cnt = {}
        pos_of_var = {}
        for side, stack in ((L, self.left), (R, self.right)):
            n = min(r, len(stack))
            for i in range(n):
                b = stack[-1 - i]
                if b[1] == 1 or b[1] == INF or (side, i) in fixed_pos:
                    win[side].append((b[0], 'c', b[1]))
                else:
                    v = self.new_var()
                    start_cnt[v] = b[1]
                    pos_of_var[v] = (side, i)
                    win[side].append((b[0], 'v', v))
        try:
            res = self.attempt(q0, d0, win, start_cnt, delta)
        except ProofFail as e:
            self.failed_proofs += 1
            if self.verbose:
                print('  proof fail r=%d delta=%d: %s' % (r, delta, e))
            if len(e.args) > 2:
                return set(pos_of_var[v] for v in e.args[1] if v in pos_of_var)
            if len(e.args) > 1:
                return set(pos_of_var[v] for v in e.args[1] if v in pos_of_var and start_cnt[v] <= 4)
            return None
        if res is None:
            self.failed_proofs += 1
            return None
        win, start_cnt, diffs, steps, minc, notight, level = res
        script = self._attempt_script
        mins = {}
        for v, c0 in start_cnt.items():
            if level == 1 and v not in notight:
                mins[v] = max(1, c0 - minc.get(v, c0))
            else:
                mins[v] = c0
        # steps currently in terms of x (start count = x + c0); rule var y = count - mins
        sub = {v: Aff.var(v, mins[v] - start_cnt[v]) for v in start_cnt}
        steps = steps.subst(sub)
        # meta rules / untightened vars: try to re-prove with smaller start counts
        if any(mins[v] > 1 for v in mins) and (level > 1 or notight):
            done = False
            t = 1
            while not done and t < 2 * max(mins.values()):
                trial = {v: min(mins[v], t) for v in mins}
                for it in range(40):
                    try:
                        res2 = self.attempt(q0, d0, win, trial, delta)
                    except ProofFail as e:
                        res2 = None
                        changed = False
                        if len(e.args) > 1 and len(e.args) < 3:
                            for v in e.args[1]:
                                if v in trial and trial[v] < mins[v]:
                                    trial[v] = min(mins[v], max(trial[v] * 2, trial[v] + 1))
                                    changed = True
                        if changed: continue
                        break
                    if res2 is None: break
                    win2, sc2, diffs2, steps2, minc2, nt2, lvl2 = res2
                    if win2 != win or diffs2 != diffs: break
                    mins = dict(trial)
                    steps = steps2   # start count = x + trial => rule var = x
                    level = lvl2
                    script = self._attempt_script
                    done = True
                    break
                t *= 4
        dz = {v: dd for v, dd in diffs.items() if dd != 0}
        for mon in steps.m:
            for (var, p) in mon:
                if var not in start_cnt:
                    raise AssertionError('steps depend on trimmed var')
        rule = Rule(q0, d0, [tuple(win[0]), tuple(win[1])], mins, dz, steps, delta, level,
                    '%d' % (len(self.rule_list) + 1))
        rule.script = script
        self.add_rule(rule)
        self.past.clear()
        if self.verbose:
            print('  ' + rule.describe(self.mac))
        return rule

    @staticmethod
    def trial_mins(mins):
        vs = sorted(mins)
        yield {v: 1 for v in vs}
        yield {v: min(mins[v], 2) for v in vs}
        cur = dict(mins)
        for _ in range(6):
            cur = {v: max(1, c // 2) for v, c in cur.items()}
            yield dict(cur)
            if all(c == 1 for c in cur.values()): break

    def add_rule(self, rule):
        win = rule.win
        rkey = (rule.q, rule.d, tuple(strip_blk([s, val if kind == 'c' else 2]) for s, kind, val in win[0]),
                tuple(strip_blk([s, val if kind == 'c' else 2]) for s, kind, val in win[1]))
        self.rules[rkey] = rule
        shp = (len(win[0]), len(win[1]))
        if shp not in self.shapes:
            self.shapes.append(shp)
            self.shapes.sort(key=lambda s: -(s[0] + s[1]))
        rule.idx = len(self.rule_list)
        self.rule_list.append(rule)

    def attempt(self, q0, d0, win, start_cnt, delta):
        """Symbolically run `delta` loops from window `win` with var blocks x_v + start_cnt[v].
        Returns (trimmed win, start_cnt, diffs, steps, minc, notight, level) or None; may raise ProofFail."""
        symstack = [[], []]
        for side in (L, R):
            symstack[side] = [[sym, Aff.var(val, start_cnt[val]) if kind == 'v' else val]
                              for sym, kind, val in reversed(win[side])]
        q1, d1, stacks, steps, minc, notight, level, untouched = self.sym_run(q0, d0, symstack, delta, start_cnt)
        script = list(self._last_script)
        if (q1, d1) != (q0, d0):
            return None
        win = [list(win[0]), list(win[1])]
        for side in (L, R):
            u = untouched[side]
            if u > 0:
                win[side] = win[side][:len(win[side]) - u]
                stacks[side] = stacks[side][u:]
        used = set(v for side in (L, R) for (_, kind, v) in win[side] if kind == 'v')
        sc = {v: c for v, c in start_cnt.items() if v in used}
        diffs = {}
        fixable = []
        bad = False
        for side in (L, R):
            st = stacks[side]
            w = win[side]
            if len(st) != len(w):
                return None
            for i, (sym, kind, val) in enumerate(w):
                b = st[-1 - i]
                if b[0] != sym:
                    return None
                c = b[1]
                if kind == 'c':
                    if isinstance(c, Aff) or c != val:
                        return None
                else:
                    if not isinstance(c, Aff) or set(c.t.keys()) != {val} or c.t[val] != 1:
                        if not isinstance(c, Aff) and c == sc[val]:
                            fixable.append(val)
                            continue
                        bad = True
                        continue
                    diffs[val] = c.c - sc[val]
        if fixable:
            raise ProofFail('var ends at its start constant', fixable, 'fix')
        if bad:
            return None
        self._attempt_script = script
        return win, sc, diffs, steps, minc, notight, level

    def sym_run(self, q, d, stacks, nloops, start_cnt):
        """Symbolic macro simulation for nloops loops. stacks[side]: list bottom->top of [sym, cnt]
        cnt int / INF / Aff. Raises ProofFail."""
        mac = self.mac
        steps = Poly()
        minc = dict(start_cnt)  # var -> min const seen in single-var coeff-1 counts
        notight = set()
        level = 1
        loops = 0
        untouched = [len(stacks[L]), len(stacks[R])]
        script = []
        self._last_script = script
        def push(stack, sym, n):
            if stack and stack[-1][0] == sym:
                side = L if stack is stacks[L] else R
                if len(stack) - 1 < untouched[side]: untouched[side] = len(stack) - 1
                a = stack[-1][1]
                if a == INF or n == INF:
                    stack[-1][1] = INF
                else:
                    stack[-1][1] = a + n if not (isinstance(a, int) and isinstance(n, int)) else a + n
            else:
                stack.append([sym, n])
        while loops < nloops:
            # try sub-rules
            if self.recursive:
                app = self.sym_try_rules(q, d, stacks, untouched)
                if app is not None:
                    st, lvl, rname = app
                    script.append((loops, rname))
                    steps = steps + st
                    level = max(level, lvl + 1)
                    loops += 1
                    notight.update(start_cnt.keys())
                    continue
            rd = stacks[R] if d == R else stacks[L]
            wr = stacks[L] if d == R else stacks[R]
            if not rd:
                raise ProofFail('wall')
            rside = R if d == R else L
            if len(rd) - 1 < untouched[rside]: untouched[rside] = len(rd) - 1
            top = rd[-1]
            tr = mac.trans(q, d, top[0])
            loops += 1
            if tr[0] == 'HALT' or tr[0] == 'LOOP':
                raise ProofFail('halt/loop in proof')
            nb, nq, nd, s = tr
            c = top[1]
            if nq == q and nd == d:
                if c == INF:
                    raise ProofFail('inf chain')
                rd.pop()
                push(wr, nb, c)
                steps = steps + Poly.from_aff(to_aff(c)) * s
                if isinstance(c, Aff):
                    for v in c.t:
                        notight.add(v) if len(c.t) > 1 or c.t[v] != 1 else None
            else:
                if c != INF:
                    if isinstance(c, Aff):
                        if not c.always_ge(1):
                            raise ProofFail('count may be 0', list(c.t.keys()))
                        c2 = c - 1
                        if len(c2.t) == 1 and list(c2.t.values())[0] == 1:
                            v = next(iter(c2.t))
                            if c2.c < minc[v]: minc[v] = c2.c
                        else:
                            notight.update(c2.t.keys())
                        top[1] = c2
                    else:
                        if c == 1: rd.pop()
                        else: top[1] = c - 1
                if nd == d:
                    push(wr, nb, 1)
                else:
                    push(rd, nb, 1)
                q, d = nq, nd
                steps = steps + s
            # multi-var counts disable tightening for involved vars
            for stck in stacks:
                for b in stck:
                    cc = b[1]
                    if isinstance(cc, Aff) and (len(cc.t) > 1 or any(a != 1 for a in cc.t.values())):
                        notight.update(cc.t.keys())
        return q, d, stacks, steps, minc, notight, level, untouched

    def sym_try_rules(self, q, d, stacks, untouched):
        """Try to apply a proven rule to a symbolic configuration.
        Returns (steps Poly, level) and mutates stacks, or None."""
        nl, nr = len(stacks[L]), len(stacks[R])
        for a, b in self.shapes:
            if a > nl or b > nr: continue
            kl = tuple(strip_sym(stacks[L][-i]) for i in range(1, a + 1))
            kr = tuple(strip_sym(stacks[R][-i]) for i in range(1, b + 1))
            rule = self.rules.get((q, d, kl, kr))
            if rule is None or rule.level >= self.max_level:
                continue
            res = self.sym_apply(rule, stacks)
            if res is not None:
                untouched[L] = min(untouched[L], nl - a - 1)
                untouched[R] = min(untouched[R], nr - b - 1)
                return res, rule.level, rule.name
        for a, b in self.gshapes:
            if a > nl or b > nr: continue
            kl = tuple(strip_sym(stacks[L][-i]) for i in range(1, a + 1))
            kr = tuple(strip_sym(stacks[R][-i]) for i in range(1, b + 1))
            for g in self.grules.get((q, d, kl, kr), ()):
                if g.level >= self.max_level: continue
                res = self.sym_gapply(g, stacks)
                if res is not None:
                    untouched[L] = min(untouched[L], nl - a - 1)
                    untouched[R] = min(untouched[R], nr - b - 1)
                    return res, g.level, g.name
        return None

    def sym_gapply(self, g, stacks):
        env = {}
        for side in (L, R):
            st = stacks[side]
            for i, (sym, kind, val) in enumerate(g.win[side]):
                b = st[-1 - i]
                if b[0] != sym: return None
                c = b[1]
                if kind == 'c':
                    if isinstance(c, Aff) or c != val: return None
                else:
                    if c == INF: return None
                    m, c0 = g.mods[val]
                    e = to_aff(c) - c0
                    if e.c < 0 or e.c % m or any(a % m or a < 0 for a in e.t.values()): return None
                    env[val] = Aff(e.c // m, {x: a // m for x, a in e.t.items()})
        S = g.steps.subst({v: Poly.from_aff(env[v]) for v in env})
        for side in (L, R):
            st = stacks[side]
            del st[len(st) - len(g.win[side]):]
            for sym, kind, val in reversed(g.endwin[side]):
                if kind == 'c':
                    cnt = val
                else:
                    cnt = val.subst(env)
                    if cnt.is_const():
                        cnt = cnt.c
                        if cnt < 0: raise ProofFail('negative')
                        if cnt == 0: continue
                    elif not cnt.nonneg_coeffs() or cnt.c < 0:
                        raise ProofFail('neg coeff')
                if st and st[-1][0] == sym:
                    a0 = st[-1][1]
                    st[-1][1] = INF if (a0 == INF or cnt == INF) else a0 + cnt
                else:
                    st.append([sym, cnt])
        return S

    def sym_apply(self, rule, stacks):
        if rule.infinite:
            return None
        env = {}
        for side in (L, R):
            win = rule.win[side]
            st = stacks[side]
            if len(win) > len(st): return None
            for i, (sym, kind, val) in enumerate(win):
                b = st[-1 - i]
                if b[0] != sym: return None
                c = b[1]
                if kind == 'c':
                    if isinstance(c, Aff) or c != val: return None
                else:
                    if c == INF: return None
                    m = rule.mins[val]
                    ca = to_aff(c)
                    if not ca.always_ge(m): return None
                    env[val] = ca - m
        # number of applications n (affine)
        n = None
        for v in rule.dec:
            dd = -rule.diffs[v]
            e = env[v]
            if e.is_const():
                nv = Aff(e.c // dd + 1)
            elif dd == 1:
                nv = e + 1
            else:
                if all(a % dd == 0 for a in e.t.values()):
                    nv = Aff(e.c // dd + 1, {x: a // dd for x, a in e.t.items()})
                else:
                    self._modfail = (list(e.t.keys()), dd)
                    return None
            if n is None:
                n = nv
            else:
                diff = nv - n
                if diff.always_ge(0):
                    pass
                elif (n - nv).always_ge(0):
                    n = nv
                else:
                    return None
        # steps = sum_{k=0}^{n-1} P(env + k*d)
        K = ('k',)
        Kv = -7
        sub = {}
        for v in env:
            sub[v] = Poly.from_aff(env[v]) + Poly({((Kv, 1),): Fraction(rule.diffs.get(v, 0))} if rule.diffs.get(v, 0) else {})
        P = rule.steps.subst(sub)
        S = poly_sum_over(P, Kv, n)
        # rewrite
        for side in (L, R):
            win = rule.win[side]
            st = stacks[side]
            del st[len(st) - len(win):]
            for sym, kind, val in reversed(win):
                if kind == 'c':
                    cnt = val
                else:
                    cnt = env[val] + rule.mins[val] + n * rule.diffs.get(val, 0)
                    if cnt.is_const():
                        cnt = cnt.c
                        if cnt == 0: continue
                        if cnt < 0: raise ProofFail('negative')
                    elif not cnt.nonneg_coeffs():
                        raise ProofFail('neg coeff')
                if st and st[-1][0] == sym:
                    a = st[-1][1]
                    st[-1][1] = INF if (a == INF or cnt == INF) else a + cnt
                else:
                    st.append([sym, cnt])
        return S

    # ---- reporting
    def tape_str(self, maxblocks=40):
        mac = self.mac
        def b2s(b):
            s = mac.sym_str(b[0])
            return '%s^%s' % (s, numstr(b[1]))
        lf = [b2s(b) for b in self.left]
        rt = [b2s(b) for b in reversed(self.right)]
        st = chr(65 + self.q)
        head = ('<%s' % st) if self.d == L else ('%s>' % st)
        s = lf + [head] + rt
        if len(s) > maxblocks:
            s = s[:maxblocks // 2] + ['...'] + s[-maxblocks // 2:]
        out = ' '.join(s)
        if len(out) > 2000: out = out[:1000] + ' ... ' + out[-1000:]
        return out

    def ones(self):
        tot = 0
        for st in (self.left, self.right):
            for b in st:
                if b[1] != INF:
                    tot += bin(b[0]).count('1') * b[1]
        return tot


def run_machine(tmstr, k, time_limit=5.0, recursive=True, verbose=False, max_steps=None):
    tm = parse_tm(tmstr)
    sim = Sim(tm, k, recursive=recursive, verbose=verbose)
    st = sim.run(time_limit=time_limit, max_steps=max_steps)
    return sim

def export_cert(sim, tmstr, k, off, nmin, claim=None):
    mac = sim.mac
    rules = []
    for r in sim.rule_list:
        if getattr(r, 'general', False):
            def gb(b, r=r):
                sym, kind, val = b
                s = mac.sym_str(sym)
                if kind == 'c':
                    return {'sym': s, 'fixed': 'inf' if val == INF else val}
                m, c = r.mods[val]
                return {'sym': s, 'var': 'y%d' % val, 'mod': m, 'min': c}
            def ge(b):
                sym, kind, val = b
                s = mac.sym_str(sym)
                if kind == 'c':
                    return {'sym': s, 'fixed': 'inf' if val == INF else val}
                e = {'const': val.c}
                for v, a in val.t.items(): e['y%d' % v] = a
                return {'sym': s, 'expr': e}
            rules.append({'name': r.name, 'type': 'general', 'state': chr(65 + r.q), 'dir': 'R' if r.d == R else 'L',
                          'left': [gb(b) for b in r.win[L]], 'right': [gb(b) for b in r.win[R]],
                          'end_left': [ge(b) for b in r.endwin[L]], 'end_right': [ge(b) for b in r.endwin[R]],
                          'loops': r.loops, 'level': r.level,
                          'script': [[i, nm] for i, nm in r.script]})
            continue
        def blk(b):
            sym, kind, val = b
            s = mac.sym_str(sym)
            if kind == 'c':
                return {'sym': s, 'fixed': 'inf' if val == INF else val}
            return {'sym': s, 'var': 'x%d' % val, 'min': r.mins[val]}
        rules.append({'name': r.name, 'state': chr(65 + r.q), 'dir': 'R' if r.d == R else 'L',
                      'left': [blk(b) for b in r.win[L]], 'right': [blk(b) for b in r.win[R]],
                      'diffs': {'x%d' % v: dd for v, dd in r.diffs.items()},
                      'loops': r.loops, 'level': r.level,
                      'script': [[i, nm] for i, nm in getattr(r, 'script', [])],
                      'steps_claimed': repr(r.steps)})
    cert = {'machine': tmstr, 'k': k, 'off': off, 'direct_steps_min': nmin,
            'rules': rules, 'claim': claim or sim.status,
            'log': [[int(a), sim.rule_list[b].name] for a, b in zip(sim.log_loop, sim.log_rule)],
            'loops_total': sim.loops}
    if sim.status == 'HALT':
        cert['claimed_steps'] = str(sim.steps)
        cert['claimed_ones'] = str(sim.ones())
    return cert

# ---------------------------------------------------------------- direct sim + block finder

def direct(tm, nsteps, size=1 << 16):
    """Direct simulation on a bytearray. Returns (tape, origin, head, state, steps, lastmove, status)."""
    tape = bytearray(size)
    pos = size // 2
    origin = pos
    q = 0
    steps = 0
    lastmove = R
    lo = hi = pos
    while steps < nsteps:
        t = tm[q][tape[pos]]
        if t is None:
            return tape, origin, pos, q, steps + 1, lastmove, 'HALT', lo, hi
        w, mv, q = t
        tape[pos] = w
        if mv == R:
            pos += 1; lastmove = R
            if pos > hi:
                hi = pos
                if pos >= len(tape) - 1:
                    return tape, origin, pos, q, steps + 1, lastmove, 'OVERFLOW', lo, hi
        else:
            pos -= 1; lastmove = L
            if pos < lo:
                lo = pos
                if pos <= 0:
                    return tape, origin, pos, q, steps + 1, lastmove, 'OVERFLOW', lo, hi
        steps += 1
    return tape, origin, pos, q, steps, lastmove, 'RUNNING', lo, hi

def compress_runs(cells, k, o):
    """number of RLE runs of the cell list chunked in k-blocks starting at offset o"""
    runs = 0
    prev = None
    n = len(cells)
    i = o
    while i + k <= n:
        b = bytes(cells[i:i + k])
        if b != prev:
            runs += 1; prev = b
        i += k
    return runs

def find_blocks(tm, nsteps=200000, kmax=12, top=6):
    tape, origin, pos, q, steps, lm, status, lo, hi = direct(tm, nsteps)
    if status != 'RUNNING':
        return [(1, 0, 0)], status
    cells = tape[lo - 24: hi + 25]
    base = lo - 24
    cands = []
    for k in range(1, kmax + 1):
        best = None
        for o in range(k):
            r = compress_runs(cells, k, o)
            if best is None or r < best[0]:
                best = (r, o)
        # offset relative to origin: block grid positions p with (p - origin) % k == off
        off = (base + best[1] - origin) % k
        nchunks = max(1, (len(cells) - best[1]) // k)
        cands.append((best[0] / nchunks * (1 + 0.01 * k), k, off))
    cands.sort()
    return [(k, off, sc) for sc, k, off in cands[:top]], status

def sim_from_direct(tm, k, off, nsteps_min, recursive=True, verbose=False):
    """Run direct sim >= nsteps_min steps until the head enters a block of grid (k, off)
    at its boundary, then build a macro Sim from that configuration."""
    size = 1 << 16
    tape = bytearray(size)
    pos = size // 2
    origin = pos
    q = 0
    steps = 0
    lo = hi = pos
    while True:
        t = tm[q][tape[pos]]
        if t is None:
            sim = Sim(tm, k, recursive=recursive, verbose=verbose)
            sim.status = 'HALT'; sim.steps = steps + 1
            return sim
        w, mv, q = t
        tape[pos] = w
        pos += 1 if mv == R else -1
        steps += 1
        lo = min(lo, pos); hi = max(hi, pos)
        if pos <= k + 1 or pos >= size - k - 2:
            raise RuntimeError('direct tape overflow in sim_from_direct')
        if steps >= nsteps_min:
            rel = (pos - origin - off) % k
            if (mv == R and rel == 0) or (mv == L and rel == k - 1):
                break
    sim = Sim(tm, k, recursive=recursive, verbose=verbose)
    sim.q = q
    sim.d = mv
    # block containing pos starts at bstart
    if mv == R:
        first_right = pos
    else:
        first_right = pos + 1
    # blocks to the right: start at first_right, step k, until beyond hi
    def blk(p):
        return sum(tape[p + i] << i for i in range(k))
    right = [[0, INF]]
    lefts = [[0, INF]]
    p = first_right
    rb = []
    while p <= hi + k:
        rb.append(blk(p)); p += k
    while rb and rb[-1] == 0: rb.pop()
    for b in reversed(rb):
        Sim.push(right, b, 1)
    p = first_right - k
    lb = []
    while p + k - 1 >= lo - k:
        lb.append(blk(p)); p -= k
    while lb and lb[-1] == 0: lb.pop()
    for b in reversed(lb):
        Sim.push(lefts, b, 1)
    sim.left, sim.right = lefts, right
    sim.steps = steps
    return sim


if __name__ == '__main__':
    tmstr = sys.argv[1]
    k = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    tl = float(sys.argv[3]) if len(sys.argv) > 3 else 5
    sim = run_machine(tmstr, k, tl, verbose='-v' in sys.argv)
    print('status', sim.status, 'steps', sim.steps if sim.steps < 10**30 else '~10^%d' % (len(str(sim.steps)) - 1),
          'loops', sim.loops, 'rules', len(sim.rule_list), 'apps', sim.rule_apps, 'failed', sim.failed_proofs)
    if sim.status == 'HALT':
        print('ones', sim.ones())
    print(sim.tape_str())
    for rl in sim.rule_list[:30]:
        print(rl.describe(sim.mac))
