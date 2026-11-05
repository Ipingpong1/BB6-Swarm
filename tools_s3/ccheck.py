#!/usr/bin/env python3
"""s3-counters certificate checker (self-contained; imports nothing from the s3 prover/explorer code).

Checks non-halting certificates built from *symbolic configurations*: tapes whose blocks have
exponents that are affine expressions (non-negative integer coefficients) in natural-number variables.

Configuration syntax (head directed, as in sligocki's notation):
    0^inf 1^a (01)^2b+1 0 A> 1^c 0^inf      A> : head in state A reading the first cell to its right
    0^inf 1^a <B 0 1^n 0^inf               <B : head in state B reading the last cell to its left
A side that does not end in 0^inf is *open* (rest of tape unspecified) -- only allowed in rules.
Tokens: BITS, BITS^EXPR, (BITS)^EXPR, 0^inf; EXPR := term(+term)*, term := INT | VAR | INT VAR | INT*VAR.

Proof instructions (lists):
  ["steps", N]          N single TM steps (head cell must be determined; halting => error)
  ["chain"]             shift rule over the whole block the head faces:  q> w^e -> w'^e q>  (verified
                        by simulating q on the single word w: it must leave w on the far side in state q)
  ["run_to", CONFIG]    repeat basic ops (chain if possible, else single step) until the config equals CONFIG
  ["run_goal"]          (rule proofs) basic ops until the config equals the rule's RHS
  ["rule", NAME, {var: EXPR}]   apply an earlier proven rule with explicit variable assignment
  ["ih", {var: EXPR}]   inductive hypothesis (inside the inductive case; induction var must map to itself)
  ["assert", CONFIG]    current config must equal CONFIG (string equality of tapes); continue with CONFIG's form
  ["split", VAR, "mod", q, [proof_0..proof_{q-1}]]      case VAR = q*VAR + r
  ["split", VAR, "lt", t, [proof_0..proof_{t-1}, proof_ge]]   cases VAR = 0..t-1 and VAR = VAR + t
  ["goal", SHAPE, {var: EXPR}]  (invariant proofs) current config must equal instance of SHAPE
A rule's proof (or each branch of it) ends with the config equal to the RHS (checked automatically).

Certificate (JSON):
  {"machine": ..., "rules": [{"name","lhs","rhs","induction": VAR|null, "proof" | ("base","step")}],
   "shapes": [{"name","config","proof"}], "start": {"proof"}}
Soundness argument: rules are proved by (inductive) symbolic simulation; every shape instance reaches an
instance of a shape after >= 1 TM step (each branch must contain >= 1 explicit TM step); the blank start
configuration reaches a shape instance. Hence the machine never halts.
"""
import json, re, sys

# ---------------------------------------------------------------- expressions
class Expr:
    """const + sum coef*var, integer coefficients.  'valid' = all coefficients and const >= 0."""
    __slots__ = ('c', 't')
    def __init__(self, c=0, t=None):
        self.c = c; self.t = {k: v for k, v in (t or {}).items() if v != 0}
    def key(self): return (self.c, tuple(sorted(self.t.items())))
    def __eq__(self, o): return isinstance(o, Expr) and self.key() == o.key()
    def __hash__(self): return hash(self.key())
    def __add__(self, o):
        if isinstance(o, int): o = Expr(o)
        t = dict(self.t)
        for k, v in o.t.items(): t[k] = t.get(k, 0) + v
        return Expr(self.c + o.c, t)
    def __sub__(self, o):
        if isinstance(o, int): o = Expr(o)
        return self + Expr(-o.c, {k: -v for k, v in o.t.items()})
    def scale(self, k): return Expr(self.c * k, {v: c * k for v, c in self.t.items()})
    def valid(self): return self.c >= 0 and all(v >= 0 for v in self.t.values())
    def is_const(self): return not self.t
    def is_zero(self): return self.c == 0 and not self.t
    def subst(self, s):
        r = Expr(self.c)
        for v, c in self.t.items():
            r = r + (s[v].scale(c) if v in s else Expr(0, {v: c}))
        return r
    def vars(self): return set(self.t)
    def __repr__(self):
        parts = []
        for v, c in sorted(self.t.items()): parts.append(v if c == 1 else '%d%s' % (c, v))
        if self.c or not parts: parts.append(str(self.c))
        return '+'.join(parts)

VAR_RE = re.compile(r'^[a-z][a-z0-9_]*$')
def parse_expr(s):
    s = str(s).replace(' ', '')
    if s == '': raise ValueError('empty expr')
    e = Expr(0)
    for term in s.split('+'):
        m = re.match(r'^(\d*)\*?([a-z][a-z0-9_]*)?$', term)
        if not m or (m.group(1) == '' and m.group(2) is None): raise ValueError('bad term %r' % term)
        k = int(m.group(1)) if m.group(1) else 1
        e = e + (Expr(0, {m.group(2): k}) if m.group(2) else Expr(k))
    if not e.valid(): raise ValueError('negative expr')
    return e

# ---------------------------------------------------------------- tapes
# A side is a list of items read OUTWARD from the head: ('b', bit) or ('r', word, Expr) where word is
# a tuple of bits in outward order and Expr is non-constant.  Plus a flag inf (True: followed by 0^inf).

def mk_block(word, e):
    """item list for word^e (word outward order)."""
    if e.is_const(): return [('b', x) for _ in range(e.c) for x in word]
    return [('r', tuple(word), e)]

def primitive(word):
    n = len(word)
    for p in range(1, n + 1):
        if n % p == 0 and word[:p] * (n // p) == word: return word[:p], n // p
    return word, 1

def normalize(items, inf):
    """canonical-ish form; every rewrite is a string identity valid for all variable values."""
    out = []
    for it in items:
        if it[0] == 'r':
            w, k = primitive(it[1]); e = it[2].scale(k)
            if e.is_zero(): continue
            out.extend(mk_block(w, e))
        else: out.append(it)
    changed = True; guard = 0
    while changed:
        changed = False; guard += 1
        if guard > 100000: raise CheckError('normalize: no convergence')
        # merge adjacent blocks with the same word
        res = []
        for it in out:
            if it[0] == 'r' and res and res[-1][0] == 'r' and res[-1][1] == it[1]:
                res[-1] = ('r', it[1], res[-1][2] + it[2]); changed = True
            else: res.append(it)
        out = res
        # move a literal bit outward across a block:  c (y c)^e == (c y)^e c
        for i in range(len(out) - 1):
            if out[i][0] == 'b' and out[i + 1][0] == 'r' and out[i + 1][1][-1] == out[i][1]:
                w = out[i + 1][1]; nw = (w[-1],) + w[:-1]
                out[i:i + 2] = [('r', nw, out[i + 1][2]), out[i]]; changed = True; break
        if changed: continue
        # absorb a literal copy of the word right after (outward of) a block: w^e w == w^(e+1)
        for i in range(len(out)):
            if out[i][0] == 'r':
                w = out[i][1]; L = len(w)
                if len(out) >= i + 1 + L and all(out[i + 1 + j] == ('b', w[j]) for j in range(L)):
                    out[i:i + 1 + L] = [('r', w, out[i][2] + 1)]; changed = True; break
        if changed: continue
        if inf:   # drop outermost zeros
            while out and (out[-1] == ('b', 0) or (out[-1][0] == 'r' and set(out[-1][1]) == {0})):
                out.pop(); changed = True
    return tuple(out)

class Config:
    __slots__ = ('L', 'R', 'Linf', 'Rinf', 'q', 'd')
    def __init__(self, L, R, Linf, Rinf, q, d):
        self.L, self.R, self.Linf, self.Rinf, self.q, self.d = list(L), list(R), Linf, Rinf, q, d
    def copy(self): return Config(self.L, self.R, self.Linf, self.Rinf, self.q, self.d)
    def vars(self):
        s = set()
        for it in self.L + self.R:
            if it[0] == 'r': s |= it[2].vars()
        return s
    def subst(self, s):
        def sub(items):
            r = []
            for it in items:
                if it[0] == 'r': r.extend(mk_block(it[1], it[2].subst(s)))
                else: r.append(it)
            return r
        for v, e in s.items():
            if not e.valid(): raise CheckError('invalid substitution %s=%s' % (v, e))
        return Config(sub(self.L), sub(self.R), self.Linf, self.Rinf, self.q, self.d)
    def nkey(self):
        return (normalize(self.L, self.Linf), normalize(self.R, self.Rinf), self.Linf, self.Rinf, self.q, self.d)
    def __repr__(self):
        def side(items, rev):
            toks = []
            for it in items:
                if it[0] == 'b': toks.append(str(it[1]))
                else:
                    w = it[1][::-1] if rev else it[1]
                    ws = ''.join(map(str, w)); toks.append(('(%s)' % ws if len(ws) > 1 else ws) + '^' + repr(it[2]))
            return toks[::-1] if rev else toks
        l = (['0^inf'] if self.Linf else []) + side(self.L, True)
        r = side(self.R, False) + (['0^inf'] if self.Rinf else [])
        h = ('%s>' % 'ABCDEF'[self.q]) if self.d == 1 else ('<%s' % 'ABCDEF'[self.q])
        return ' '.join(l + [h] + r)

def parse_config(s):
    toks = s.split()
    hi = [i for i, t in enumerate(toks) if re.match(r'^([A-F]>|<[A-F])$', t)]
    if len(hi) != 1: raise ValueError('config needs exactly one head token: %r' % s)
    hi = hi[0]; h = toks[hi]
    q, d = (ord(h[0]) - 65, 1) if h.endswith('>') else (ord(h[1]) - 65, -1)
    def side(ts):
        items = []
        for t in ts:
            m = re.match(r'^\(?([01]+)\)?(?:\^(.+))?$', t)
            if not m: raise ValueError('bad token %r' % t)
            w = tuple(int(x) for x in m.group(1))
            e = parse_expr(m.group(2)) if m.group(2) else Expr(1)
            if len(w) > 1 and m.group(2) is not None and not t.startswith('('):
                raise ValueError('multi-bit block needs parentheses: %r' % t)
            items.extend(mk_block(w, e))
        return items
    lt = toks[:hi]; rt = toks[hi + 1:]
    Linf = bool(lt) and lt[0] == '0^inf'; Rinf = bool(rt) and rt[-1] == '0^inf'
    if Linf: lt = lt[1:]
    if Rinf: rt = rt[:-1]
    if any(t == '0^inf' for t in lt + rt): raise ValueError('0^inf only at the ends')
    L = side(lt)   # left-to-right order
    Lout = [(it[0], it[1]) if it[0] == 'b' else ('r', it[1][::-1], it[2]) for it in L[::-1]]
    return Config(Lout, side(rt), Linf, Rinf, q, d)

class CheckError(Exception): pass

def expand_bits(items):
    """bit list of an item list whose blocks all have constant exponents (None if some block is symbolic)."""
    out = []
    for it in items:
        if it[0] == 'b': out.append(it[1])
        elif it[2].is_const(): out.extend(list(it[1]) * it[2].c)
        else: return None
    return out

def regroup(items, maxw=3):
    """representation change: maximal runs of literal bits are re-written as constant-exponent blocks of a
    repeated short word (>= 2 copies).  Symbolic blocks are kept.  The result is verified to denote the
    same string (segment by segment)."""
    out = []; lit = []
    def flush():
        i = 0; seg = []
        while i < len(lit):
            best = None
            for L in range(1, maxw + 1):
                w = tuple(lit[i:i + L])
                if len(w) < L: break
                k = 1
                while tuple(lit[i + k * L:i + (k + 1) * L]) == w: k += 1
                if k >= 2 and (best is None or k * L > best[1] * len(best[0])): best = (w, k)
            if best: seg.append(('r', best[0], Expr(best[1]))); i += best[1] * len(best[0])
            else: seg.append(('b', lit[i])); i += 1
        if expand_bits(seg) != lit: raise CheckError('internal: regroup changed the string')
        out.extend(seg); lit.clear()
    for it in items:
        if it[0] == 'b': lit.append(it[1])
        elif it[2].is_const(): lit.extend(list(it[1]) * it[2].c)
        else: flush(); out.append(it)
    flush()
    return out

# ---------------------------------------------------------------- machine
def parse_tm(m):
    T = {}
    parts = m.split('_')
    if len(parts) > 26: raise CheckError('bad machine')
    for s, p in enumerate(parts):
        for b in range(2):
            t = p[3 * b:3 * b + 3]
            T[(s, b)] = None if t[0] == '-' else (int(t[0]), 1 if t[1] == 'R' else -1, ord(t[2]) - 65)
    return T

class Checker:
    def __init__(self, machine):
        self.T = parse_tm(machine); self.rules = {}; self.log = []
        self.ops = 0
    # --- low level
    def facing(self, c):
        return (c.R, c.Rinf) if c.d == 1 else (c.L, c.Linf)
    def peel_front(self, items, inf):
        """make items[0] a literal bit (expanding a block with exponent >= 1); returns new list or raises."""
        if not items:
            if inf: return [('b', 0)]
            raise CheckError('head reads beyond the specified part of an open side')
        it = items[0]
        if it[0] == 'b': return items
        if it[2].c >= 1:
            return [('b', x) for x in it[1]] + ([('r', it[1], it[2] - 1)] if not (it[2] - 1).is_zero() else []) + items[1:]
        # block may be empty: if the cell after it equals the block's first cell, rotate:
        #   (c y)^e c Z  ==  c (y c)^e Z   (identity for every e >= 0)
        try:
            rest = self.peel_front(items[1:], inf)
        except CheckError:
            rest = None
        w = it[1]
        if rest is not None and rest[0] == ('b', w[0]):
            return [('b', w[0]), ('r', w[1:] + w[:1], it[2])] + rest[1:]
        raise CheckError('head cell undetermined: block %s^%s may be empty' % (''.join(map(str, it[1])), it[2]))
    def single_step(self, c):
        side, inf = self.facing(c)
        side = self.peel_front(side, inf)
        b = side[0][1]
        tr = self.T[(c.q, b)]
        if tr is None: raise CheckError('reached halting transition %s%d' % ('ABCDEF'[c.q], b))
        w, mv, nq = tr
        rest = side[1:]
        if c.d == 1:
            if mv == 1: c.L = [('b', w)] + c.L; c.R = rest
            else: c.R = [('b', w)] + rest; c.d = -1
        else:
            if mv == -1: c.R = [('b', w)] + c.R; c.L = rest
            else: c.L = [('b', w)] + rest; c.d = 1
        c.q = nq; self.ops += 1
        return 1
    def chain(self, c):
        """returns number of block copies' local steps (>=1 if exponent const>=1) or raises."""
        side, inf = self.facing(c)
        if not side or side[0][0] != 'r': raise CheckError('chain: head does not face a symbolic block')
        word, e = side[0][1], side[0][2]
        cells = list(word); pos = 0; q = c.q; n = 0; seen = set()
        while 0 <= pos < len(cells):
            st = (q, pos, tuple(cells))
            if st in seen: raise CheckError('chain: loops inside block')
            seen.add(st)
            tr = self.T[(q, cells[pos])]
            if tr is None: raise CheckError('chain: halts inside block')
            w, mv, nq = tr; cells[pos] = w
            pos += mv * c.d   # outward = +1
            q = nq; n += 1
        if pos != len(cells) or q != c.q: raise CheckError('chain: block not traversed in the same state')
        nb = ('r', tuple(cells[::-1]), e)   # reversed: other side reads in the opposite direction
        if c.d == 1: c.R = side[1:]; c.L = [nb] + c.L
        else: c.L = side[1:]; c.R = [nb] + c.R
        self.ops += 1
        return n * e.c
    def basic(self, c):
        side, inf = self.facing(c)
        if side and side[0][0] == 'r':
            try:
                saved = c.copy(); return self.chain(c)
            except CheckError:
                c.L, c.R, c.q, c.d = saved.L, saved.R, saved.q, saved.d
        return self.single_step(c)
    # --- equality / matching
    def equal(self, a, b):
        return a.nkey() == b.nkey()
    def strip(self, C, Cinf, P, Pinf):
        """C, P outward item lists; returns remainder of C after removing prefix P, or None."""
        C = list(C); P = list(P)
        while P:
            p = P[0]
            if not C:
                if not Cinf: return None
                if p == ('b', 0): P.pop(0); continue
                if p[0] == 'r' and set(p[1]) == {0}: P.pop(0); continue
                if p[0] == 'r' and p[2].c >= 1:
                    P = [('b', x) for x in p[1]] + ([('r', p[1], p[2] - 1)] if not (p[2] - 1).is_zero() else []) + P[1:]; continue
                return None
            c = C[0]
            if p[0] == 'b' and c[0] == 'b':
                if p != c: return None
                P.pop(0); C.pop(0); continue
            if p[0] == 'r' and c[0] == 'r' and p[1] == c[1]:
                d1 = c[2] - p[2]; d2 = p[2] - c[2]
                if d1.valid():
                    P.pop(0); C = mk_block(c[1], d1) + C[1:]; continue
                if d2.valid():
                    C.pop(0); P = mk_block(p[1], d2) + P[1:]; continue
                return None
            if c[0] == 'r' and c[2].c >= 1 and p[0] == 'b':
                C = [('b', x) for x in c[1]] + ([('r', c[1], c[2] - 1)] if not (c[2] - 1).is_zero() else []) + C[1:]; continue
            if p[0] == 'r' and p[2].c >= 1:
                P = [('b', x) for x in p[1]] + ([('r', p[1], p[2] - 1)] if not (p[2] - 1).is_zero() else []) + P[1:]; continue
            if c[0] == 'r' and c[2].c >= 1:
                C = [('b', x) for x in c[1]] + ([('r', c[1], c[2] - 1)] if not (c[2] - 1).is_zero() else []) + C[1:]; continue
            return None
        if Pinf:   # remainder must be blank
            if not Cinf: return None
            if normalize(C, True): return None
            return []
        return C
    def strip_any(self, C, Cinf, P, Pinf):
        for cc in (C, list(normalize(C, Cinf))):
            for pp in (P, list(normalize(P, Pinf))):
                r = self.strip(cc, Cinf, pp, Pinf)
                if r is not None: return r
        return None
    def apply_rule(self, c, lhs, rhs, s):
        a = lhs.subst(s); b = rhs.subst(s)
        if (a.q, a.d) != (c.q, c.d): raise CheckError('rule state/direction mismatch: %r vs %r' % (a, c))
        rl = self.strip_any(c.L, c.Linf, a.L, a.Linf)
        rr = self.strip_any(c.R, c.Rinf, a.R, a.Rinf)
        if rl is None or rr is None: raise CheckError('rule does not match\n  config %r\n  lhs    %r' % (c, a))
        c.L = b.L + rl; c.R = b.R + rr; c.q = b.q; c.d = b.d
        c.Linf = c.Linf; c.Rinf = c.Rinf
        self.ops += 1
    # --- proofs
    def run_proof(self, c, proof, goal_fn, ctx, depth=0):
        """execute proof on config c; at the end call goal_fn(c, steps).  ctx: dict(ih=(lhs,rhs,var) or None)."""
        steps = 0
        for i, ins in enumerate(proof):
            op = ins[0]
            if op == 'steps':
                for _ in range(int(ins[1])): steps += self.single_step(c)
            elif op == 'chain':
                steps += self.chain(c)
            elif op in ('run_to', 'run_goal'):
                if op == 'run_to': target = parse_config(ins[1])
                else:
                    if ctx.get('rhs') is None: raise CheckError('run_goal outside a rule proof')
                    target = ctx['rhs']
                limit = ins[2] if len(ins) > 2 else 100000
                n = 0
                while not self.equal(c, target):
                    steps += self.basic(c); n += 1
                    if n > limit: raise CheckError('run_to: target not reached within %d ops: at %r, target %r' % (limit, c, target))
                if op == 'run_to':
                    c.L, c.R, c.q, c.d = target.L, target.R, target.q, target.d
            elif op == 'rule':
                name = ins[1]
                if name not in self.rules: raise CheckError('unknown rule %s' % name)
                lhs, rhs, rv = self.rules[name]
                s = {k: parse_expr(v) for k, v in ins[2].items()}
                if set(s) != rv: raise CheckError('rule %s: assignment must cover exactly vars %s' % (name, sorted(rv)))
                self.apply_rule(c, lhs, rhs, s)
            elif op == 'ih':
                if ctx.get('ih') is None: raise CheckError('ih outside an inductive step')
                lhs, rhs, var, rv = ctx['ih']
                s = {k: parse_expr(v) for k, v in ins[1].items()}
                if set(s) != rv: raise CheckError('ih: assignment must cover exactly vars %s' % sorted(rv))
                if s[var] != Expr(0, {var: 1}): raise CheckError('ih: induction variable must map to itself')
                self.apply_rule(c, lhs, rhs, s)
            elif op == 'regroup':
                c.L = regroup(c.L); c.R = regroup(c.R)
            elif op == 'assert':
                t = parse_config(ins[1])
                if not self.equal(c, t): raise CheckError('assert failed:\n  have %r\n  want %r' % (c, t))
                c.L, c.R, c.q, c.d = t.L, t.R, t.q, t.d
            elif op == 'split':
                if ctx.get('rhs') is not None: raise CheckError('internal: rule proofs split via check_rule_branch')
                if proof[i + 1:]: raise CheckError('split must be the last instruction of a proof')
                for s, br in split_cases(ins, c.vars()):
                    ctx2 = dict(ctx); ctx2['steps_before'] = ctx.get('steps_before', 0) + steps
                    self.run_proof(c.subst(s), br, goal_fn, ctx2, depth + 1)
                return
            elif op == 'goal':
                return goal_fn(c, steps + ctx.get('steps_before', 0), ins)
            else: raise CheckError('unknown instruction %r' % (op,))
        return goal_fn(c, steps + ctx.get('steps_before', 0), None)

def compose(s1, s2):
    """substitution: first s1 then s2 (applied to rule/goal expressions)."""
    r = {k: e.subst(s2) for k, e in s1.items()}
    for k, e in s2.items():
        if k not in r: r[k] = e
    return r

def check_rules(ck, cert, out):
    for r in cert.get('rules', []):
        name = r['name']; lhs = parse_config(r['lhs']); rhs = parse_config(r['rhs'])
        if name in ck.rules: raise CheckError('duplicate rule name %s' % name)
        if (lhs.Linf, lhs.Rinf) != (rhs.Linf, rhs.Rinf): raise CheckError('rule %s: sides must agree on 0^inf' % name)
        rv = lhs.vars() | rhs.vars()
        if not rhs.vars() <= lhs.vars(): raise CheckError('rule %s: RHS has vars not in LHS' % name)
        iv = r.get('induction')
        if iv is None:
            check_rule_branch(ck, lhs.copy(), r['proof'], rhs, None, rv)
        else:
            if iv not in lhs.vars(): raise CheckError('rule %s: induction var not in LHS' % name)
            v = Expr(0, {iv: 1})
            check_rule_branch(ck, lhs.subst({iv: Expr(0)}), r['base'], rhs.subst({iv: Expr(0)}), None, rv - {iv})
            check_rule_branch(ck, lhs.subst({iv: v + 1}), r['step'], rhs.subst({iv: v + 1}), (lhs, rhs, iv, rv), rv)
        ck.rules[name] = (lhs, rhs, rv)
        out.append('rule %s OK: %r  ->  %r' % (name, lhs, rhs))

def check_rules_only(cert):
    ck = Checker(cert['machine']); out = []
    check_rules(ck, cert, out); return out

def check_certificate(cert, verbose=False):
    ck = Checker(cert['machine'])
    out = []
    check_rules(ck, cert, out)
    # ---- shapes
    shapes = {}
    for s in cert['shapes']:
        c = parse_config(s['config'])
        if not (c.Linf and c.Rinf): raise CheckError('shape %s must be a full configuration (0^inf both sides)' % s['name'])
        shapes[s['name']] = c
    def goal_shape(c, steps, ins):
        if ins is None: raise CheckError('invariant proof branch must end with goal')
        name = ins[1]
        if name not in shapes: raise CheckError('unknown shape %s' % name)
        target = shapes[name]
        s = {k: parse_expr(v) for k, v in ins[2].items()}
        if set(s) != target.vars(): raise CheckError('goal %s: assignment must cover vars %s' % (name, sorted(target.vars())))
        t = target.subst(s)
        if not ck.equal(c, t): raise CheckError('goal %s mismatch:\n  have %r\n  want %r' % (name, c, t))
        if steps < 1: raise CheckError('goal reached without any TM step')
        return True
    for s in cert['shapes']:
        c = shapes[s['name']].copy()
        ck.run_proof(c, s['proof'], goal_shape, {'allvars': c.vars()})
        out.append('shape %s OK: %r' % (s['name'], shapes[s['name']]))
    c = parse_config('0^inf A> 0^inf')
    ck.run_proof(c, cert['start']['proof'], goal_shape, {})
    out.append('start OK')
    return out

def split_subs(var, kind, k, branches):
    v = Expr(0, {var: 1})
    if kind == 'mod':
        if len(branches) != k or k < 1: raise CheckError('split mod: need %d branches' % k)
        return [{var: v.scale(k) + r} for r in range(k)]
    if kind == 'lt':
        if len(branches) != k + 1: raise CheckError('split lt: need %d branches' % (k + 1))
        return [{var: Expr(r)} for r in range(k)] + [{var: v + k}]
    raise CheckError('bad split kind')

def split_cases(ins, curvars, forbidden=()):
    """["split", VAR, "mod"|"lt", k, branches] or ["split", X, "ge", Y, k, Z, branches].
    Returns [(substitution, branch_proof)].  The substitutions cover every valuation:
      mod: X = kX+r (r<k);  lt: X = r (r<k) or X = X+k;
      ge:  X = Y+k+Z  |  X = Y+j (j<k)  |  Y = X+Z+1      (Z a fresh variable)"""
    var, kind = ins[1], ins[2]
    if var not in curvars: raise CheckError('split on unknown variable %s' % var)
    if var in forbidden: raise CheckError('cannot split on the induction variable')
    if kind in ('mod', 'lt'):
        k = int(ins[3]); branches = ins[4]
        return list(zip(split_subs(var, kind, k, branches), branches))
    if kind == 'ge':
        y, k, z, branches = ins[3], int(ins[4]), ins[5], ins[6]
        if y not in curvars or y == var: raise CheckError('ge split: bad second variable')
        if y in forbidden: raise CheckError('ge split: cannot substitute the induction variable')
        if z in curvars or z in forbidden or not VAR_RE.match(z): raise CheckError('ge split: need a fresh variable')
        if k < 0 or len(branches) != k + 2: raise CheckError('ge split: need k>=0 and k+2 branches')
        X = Expr(0, {var: 1}); Y = Expr(0, {y: 1}); Z = Expr(0, {z: 1})
        subs = [{var: Y + k + Z}] + [{var: Y + j} for j in range(k)] + [{y: X + Z + 1}]
        return list(zip(subs, branches))
    raise CheckError('bad split kind %r' % kind)

def check_rule_branch(ck, c, proof, rhs, ih, rv):
    """run a rule proof from config c; split branches substitute into the RHS target as well."""
    for i, ins in enumerate(proof):
        if ins[0] == 'split':
            if proof[i + 1:]: raise CheckError('split must be the last instruction')
            ctx = {'ih': ih, 'rhs': rhs, 'allvars': rv}
            ck.run_proof(c, proof[:i], lambda x, st, i2: x, ctx)
            forbidden = (ih[2],) if ih is not None else ()
            for s, br in split_cases(ins, c.vars() | rhs.vars(), forbidden):
                check_rule_branch(ck, c.subst(s), br, rhs.subst(s), ih, rv)
            return
    def fin(cc, st, ins):
        if ins is not None: raise CheckError('goal instruction in rule proof')
        if not ck.equal(cc, rhs): raise CheckError('rule proof ends at\n  %r\nbut RHS is\n  %r' % (cc, rhs))
        return True
    ck.run_proof(c, proof, fin, {'ih': ih, 'rhs': rhs, 'allvars': rv})

if __name__ == '__main__':
    cert = json.load(open(sys.argv[1]))
    try:
        for line in check_certificate(cert): print(line)
        print('CERTIFICATE VALID: %s does not halt' % cert['machine'])
    except CheckError as e:
        print('CERTIFICATE INVALID:', e); sys.exit(1)
