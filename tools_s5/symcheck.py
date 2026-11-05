#!/usr/bin/env python3
"""symcheck.py -- independent checker for parameterized ("symbolic configuration") non-halting proofs.

    python3 tools_s5/symcheck.py <certificate.json> [-v]

What a certificate claims
-------------------------
A set of *families* F_1..F_k of full-tape configurations, each parameterized by integer variables
with lower bounds (e.g. ``0^inf 1^a 0 (01)^b C> 0^inf`` with a>=1, b>=0), such that
  (base)    the machine started on the blank tape reaches, after ``base_steps`` steps of direct
            simulation, a configuration that is an instance of some family;
  (closure) for every family F_i and EVERY assignment of its variables satisfying the bounds,
            the machine started in F_i(vars) runs >= 1 step without halting and reaches an
            instance of some family F_j.
Then by induction the machine never halts.  The checker proves (closure) by *symbolic execution*:
it executes the machine on the parameterized configuration, where exponents are affine integer
expressions in the variables, using only the following rules, each of which is a valid
statement about ALL values of the variables:

  1. single step: the head reads a concrete symbol (a token whose exponent is provably >= 1 is
     first split as w (w)^(e-1); a token with exponent identically 0 is dropped).  Reading a
     symbol that is not provably present is never guessed -- the checker CASE-SPLITS instead.
  2. case split: if the next symbol depends on whether an exponent is 0, pick a variable v in it
     and check both branches v = lb(v) and v >= lb(v)+1 (these cover all v >= lb(v)).
  3. chain (shift) rule: if the head in state S faces (w)^e and a direct simulation of S on the
     isolated finite word w (never leaving w) exits on the far side in the same state S having
     rewritten w to w', then S> (w)^e  ==>  (w')^e S>  (and mirrored).  Proof: induction on e.
     A rotation identity x (y x)^e = (x y)^e x is used to align blocks; it holds for all e>=0.
  4. lemmas: user-supplied rules "LHS(vars) ==> RHS(vars)" on finite tape windows, themselves
     proven by this same symbolic execution (optionally by induction on one variable: base value
     plus a step case that may use the lemma for strictly smaller values of that variable).
     A lemma proof may not read outside its window, so it holds in every tape context.
  5. string identities used for normalisation: merging (w)^a (w)^b = (w)^(a+b), absorbing
     adjacent copies w (w)^e = (w)^(e+1), (u^j)^e = (u)^(j e), and 0^e next to 0^inf = 0^inf.

All arithmetic facts used are of the form "affine expression with non-negative coefficients
evaluated at the lower bounds is >= k" or syntactic equality of affine expressions, so they are
valid for every admissible assignment.  Any situation not covered (possible halt, read outside a
lemma window, unprovable exponent sign, step budget exhausted) makes the check FAIL.

This file intentionally does not import anything from the exploration tools.
"""
import json
import sys
from fractions import Fraction

VERBOSE = False

def log(*a):
    if VERBOSE:
        print(*a)

class CheckError(Exception):
    def __str__(self):
        m = super().__str__()
        return m if len(m) < 600 else m[:300] + ' ... ' + m[-250:]

class Unmatched(CheckError):
    """edge mode: an edge configuration was reached that matches no family"""
    def __init__(self, cfg, bounds, src):
        super().__init__('edge configuration %r (bounds %r) reached from family %s matches no family' % (cfg, bounds, src))
        self.cfg, self.bounds, self.src = cfg, bounds, src

class NeedSplit(Exception):
    def __init__(self, expr):
        self.expr = expr

# ----------------------------------------------------------------------------- affine expressions
class Lin:
    __slots__ = ('c', 'k')
    def __init__(self, c=0, k=None):
        self.c = int(c)
        self.k = {v: int(x) for v, x in (k or {}).items() if x != 0}
    @staticmethod
    def var(v):
        return Lin(0, {v: 1})
    def __add__(self, o):
        if isinstance(o, int): o = Lin(o)
        k = dict(self.k)
        for v, x in o.k.items(): k[v] = k.get(v, 0) + x
        return Lin(self.c + o.c, k)
    def __sub__(self, o):
        if isinstance(o, int): o = Lin(o)
        return self + o.scale(-1)
    def scale(self, m):
        return Lin(self.c * m, {v: x * m for v, x in self.k.items()})
    def is_const(self):
        return not self.k
    def __eq__(self, o):
        if isinstance(o, int): o = Lin(o)
        return self.c == o.c and self.k == o.k
    def __hash__(self):
        return hash((self.c, tuple(sorted(self.k.items()))))
    def subst(self, sigma):
        r = Lin(self.c)
        for v, x in self.k.items():
            r = r + (sigma[v].scale(x) if v in sigma else Lin(0, {v: x}))
        return r
    def vars(self):
        return set(self.k)
    def __repr__(self):
        parts = []
        for v in sorted(self.k):
            x = self.k[v]
            parts.append(('%s' % v) if x == 1 else ('%d%s' % (x, v)))
        if self.c or not parts: parts.append(str(self.c))
        return '+'.join(parts).replace('+-', '-')

def ge(e, n, bounds):
    """Is e >= n provable for all integer assignments with v >= bounds[v]?  (sound, incomplete)"""
    m = e.c
    for v, x in e.k.items():
        if x < 0:
            return False
        m += x * bounds[v]
    return m >= n

def parse_lin(s):
    """parse 'a', '2a+3', 'a+b-1', '5'"""
    s = s.replace(' ', '')
    if not s: raise CheckError('empty expression')
    out = Lin(0)
    i = 0
    sign = 1
    while i < len(s):
        if s[i] in '+-':
            sign = 1 if s[i] == '+' else -1
            i += 1
        j = i
        while j < len(s) and s[j].isdigit(): j += 1
        coef = int(s[i:j]) if j > i else None
        if j < len(s) and s[j] == '*': j += 1
        k = j
        while k < len(s) and (s[k].isalpha() or s[k] == '_' or (k > j and s[k].isdigit())): k += 1
        name = s[j:k]
        if name:
            out = out + Lin(0, {name: sign * (coef if coef is not None else 1)})
        else:
            if coef is None: raise CheckError('bad expression %r' % s)
            out = out + Lin(sign * coef)
        i = k
        sign = 1
    return out

# ----------------------------------------------------------------------------- tapes
# A side is a list of items.  Item = (word, Lin) ; concrete symbols are ('0',Lin(1)) / ('1',Lin(1)).
# Left side L is ordered far-left -> head ; right side R is ordered head -> far-right.

def primitive_root(w):
    n = len(w)
    for p in range(1, n + 1):
        if n % p == 0 and w[:p] * (n // p) == w:
            return w[:p], n // p
    return w, 1

def is_concrete(it):
    return len(it[0]) == 1 and it[1] == Lin(1)

def canon(side, bounds, is_left, closed):
    """Normalise a side (sound string identities only).  Raises CheckError on negative exponents."""
    # 1. expand constant tokens, primitive roots, drop zero tokens
    items = []
    for w, e in side:
        if not ge(e, 0, bounds):
            raise CheckError('exponent %r of (%s) not provably >= 0' % (e, w))
        if e == Lin(0):
            continue
        r, j = primitive_root(w)
        if j > 1:
            e = e.scale(j); w = r
        if e.is_const():
            for _ in range(e.c):
                for ch in w: items.append((ch, Lin(1)))
        else:
            items.append((w, e))
    # 2. absorb adjacent concrete copies into symbolic tokens; merge equal-word symbolic neighbours
    #    (identities: w (w)^e = (w)^(e+1) = (w)^e w ;  (w)^a (w)^b = (w)^(a+b))
    changed = True
    while changed:
        changed = False
        out = []
        i = 0
        while i < len(items):
            w, e = items[i]
            if e.is_const():
                out.append((w, e)); i += 1; continue
            L = len(w)
            while len(out) >= L and all(is_concrete(x) for x in out[-L:]) and ''.join(x[0] for x in out[-L:]) == w:
                del out[-L:]; e = e + 1; changed = True
            if out and not out[-1][1].is_const() and out[-1][0] == w:
                e = e + out[-1][1]; out.pop(); changed = True
            j = i + 1
            while j + L <= len(items) and all(is_concrete(x) for x in items[j:j+L]) and ''.join(x[0] for x in items[j:j+L]) == w:
                j += L; e = e + 1; changed = True
            out.append((w, e))
            i = j
        items = out
    # 3. 0^e / 0 next to 0^inf
    if closed:
        if is_left:
            while items and items[0][0] == '0':
                items.pop(0)
        else:
            while items and items[-1][0] == '0':
                items.pop()
    return items

def side_str(side, is_left):
    toks = []
    for w, e in side:
        if is_concrete((w, e)): toks.append(w)
        else: toks.append('(%s)^{%r}' % (w, e))
    return ' '.join(toks)

class Config:
    """state: int; head: '>' (reads R[0]) or '<' (reads L[-1])."""
    def __init__(self, L, Lc, state, head, R, Rc):
        self.L, self.Lc, self.state, self.head, self.R, self.Rc = L, Lc, state, head, R, Rc
    def copy(self):
        return Config(list(self.L), self.Lc, self.state, self.head, list(self.R), self.Rc)
    def canon(self, bounds):
        self.L = canon(self.L, bounds, True, self.Lc)
        self.R = canon(self.R, bounds, False, self.Rc)
        return self
    def canon_local(self, bounds, K=40):
        """canonicalise only the K items nearest the head on each side (a sub-list rewrite with
        the same sound identities); falls back to full canonicalisation for short sides."""
        if len(self.L) <= K: self.L = canon(self.L, bounds, True, self.Lc)
        else: self.L = self.L[:-K] + canon(self.L[-K:], bounds, True, False)
        if len(self.R) <= K: self.R = canon(self.R, bounds, False, self.Rc)
        else: self.R = canon(self.R[:K], bounds, False, False) + self.R[K:]
        return self
    def subst(self, sigma):
        self.L = [(w, e.subst(sigma)) for w, e in self.L]
        self.R = [(w, e.subst(sigma)) for w, e in self.R]
        return self
    def key(self):
        return (tuple(self.L), self.Lc, self.state, self.head, tuple(self.R), self.Rc)
    def __eq__(self, o):
        return self.key() == o.key()
    def __repr__(self):
        st = 'ABCDEFGH'[self.state]
        l = ('0^inf ' if self.Lc else '... ') + side_str(self.L, True)
        r = side_str(self.R, False) + (' 0^inf' if self.Rc else ' ...')
        h = (' %s> ' % st) if self.head == '>' else (' <%s ' % st)
        return (l + h + r).replace('  ', ' ')

def parse_side(toks):
    side = []
    for t in toks:
        if t.startswith('('):
            j = t.index(')')
            w = t[1:j]
            rest = t[j+1:]
            if not rest.startswith('^'): raise CheckError('bad token %r' % t)
            e = parse_lin(rest[1:].strip('{}'))
            if not w or any(ch not in '01' for ch in w): raise CheckError('bad word in %r' % t)
            side.append((w, e))
        else:
            if any(ch not in '01' for ch in t): raise CheckError('bad token %r' % t)
            for ch in t: side.append((ch, Lin(1)))
    return side

def parse_config(s):
    """e.g. '$ 1 (01)^{a+1} C> 0 (1)^n ...'   '$' = 0^inf edge, '...' = open window edge.
       head: 'C>' (reads first symbol to the right) or '<C' (reads last symbol to the left)."""
    toks = s.split()
    hi = [i for i, t in enumerate(toks) if (len(t) == 2 and t[1] == '>' and t[0].isalpha()) or (len(t) == 2 and t[0] == '<' and t[1].isalpha())]
    if len(hi) != 1: raise CheckError('config needs exactly one head token: %r' % s)
    h = hi[0]
    left, right = toks[:h], toks[h+1:]
    ht = toks[h]
    if ht[1] == '>': state, head = ord(ht[0]) - 65, '>'
    else: state, head = ord(ht[1]) - 65, '<'
    if not left or left[0] not in ('$', '...'): raise CheckError('left edge must be $ or ...: %r' % s)
    if not right or right[-1] not in ('$', '...'): raise CheckError('right edge must be $ or ...: %r' % s)
    return Config(parse_side(left[1:]), left[0] == '$', state, head, parse_side(right[:-1]), right[-1] == '$')

# ----------------------------------------------------------------------------- machine
def parse_machine(m):
    rows = m.strip().split('_')
    T = {}
    for s, row in enumerate(rows):
        if len(row) != 6: raise CheckError('bad machine row %r' % row)
        for r in range(2):
            tr = row[3*r:3*r+3]
            if tr[2] in '-ZH':
                T[(s, r)] = None
            else:
                if tr[0] not in '01' or tr[1] not in 'LR': raise CheckError('bad transition %r' % tr)
                T[(s, r)] = (int(tr[0]), tr[1], ord(tr[2]) - 65)
    return T

# ----------------------------------------------------------------------------- chain rule
def word_run(T, state, w, enter_left):
    """Simulate state on isolated word w; head starts on the leftmost (enter_left) or rightmost cell.
    Returns (exit_side 'R'|'L', exit_state, new_word, steps) or None if halts/loops."""
    tape = [int(c) for c in w]
    pos = 0 if enter_left else len(w) - 1
    st = state
    seen = set()
    steps = 0
    while 0 <= pos < len(tape):
        key = (pos, st, tuple(tape))
        if key in seen: return None
        seen.add(key)
        tr = T[(st, tape[pos])]
        if tr is None: return None
        b, d, ns = tr
        tape[pos] = b
        pos += 1 if d == 'R' else -1
        st = ns
        steps += 1
    return ('R' if pos >= len(tape) else 'L', st, ''.join(map(str, tape)), steps)

# ----------------------------------------------------------------------------- symbolic stepping
class Ctx:
    def __init__(self, T, lemmas, bounds, budget):
        self.T = T
        self.lemmas = lemmas      # list of (Lemma, ih_info or None)
        self.bounds = bounds
        self.budget = budget
        self.positive = False     # at least one machine step provably executed

def peel_right(cfg, ctx):
    """Make R[0] a concrete symbol (or detect 0^inf).  Returns symbol."""
    while True:
        if not cfg.R:
            if cfg.Rc: return 0
            raise CheckError('read outside window (right) at %r' % cfg)
        w, e = cfg.R[0]
        if e == Lin(0):
            cfg.R.pop(0); continue
        if is_concrete((w, e)): return int(w)
        if ge(e, 1, ctx.bounds):
            cfg.R[0:1] = [(ch, Lin(1)) for ch in w] + [(w, e - 1)]
            continue
        raise NeedSplit(e)

def peel_left(cfg, ctx):
    while True:
        if not cfg.L:
            if cfg.Lc: return 0
            raise CheckError('read outside window (left) at %r' % cfg)
        w, e = cfg.L[-1]
        if e == Lin(0):
            cfg.L.pop(); continue
        if is_concrete((w, e)): return int(w)
        if ge(e, 1, ctx.bounds):
            cfg.L[-1:] = [(w, e - 1)] + [(ch, Lin(1)) for ch in w]
            continue
        raise NeedSplit(e)

def single_step(cfg, ctx):
    if cfg.head == '>':
        a = peel_right(cfg, ctx)
        if cfg.R: cfg.R.pop(0)
        tr = ctx.T[(cfg.state, a)]
        if tr is None: raise CheckError('reaches undefined (halting) transition %s%d at %r' % ('ABCDEF'[cfg.state], a, cfg))
        b, d, ns = tr
        if d == 'R':
            cfg.L.append((str(b), Lin(1))); cfg.head = '>'
        else:
            cfg.R.insert(0, (str(b), Lin(1))); cfg.head = '<'
        cfg.state = ns
    else:
        a = peel_left(cfg, ctx)
        if cfg.L: cfg.L.pop()
        tr = ctx.T[(cfg.state, a)]
        if tr is None: raise CheckError('reaches undefined (halting) transition %s%d at %r' % ('ABCDEF'[cfg.state], a, cfg))
        b, d, ns = tr
        if d == 'L':
            cfg.R.insert(0, (str(b), Lin(1))); cfg.head = '<'
        else:
            cfg.L.append((str(b), Lin(1))); cfg.head = '>'
        cfg.state = ns
    ctx.positive = True

def try_chain(cfg, ctx):
    """Chain rule (with rotation alignment).  Returns True if applied."""
    if cfg.head == '>':
        # R = x_1..x_k (concrete) (w)^e ...
        k = 0
        while k < len(cfg.R) and is_concrete(cfg.R[k]): k += 1
        if k >= len(cfg.R) or k > 12: return False
        w, e = cfg.R[k]
        if e.is_const(): return False
        x = ''.join(it[0] for it in cfg.R[:k])
        if len(x) > len(w) or not w.endswith(x):
            # try with no rotation only if k == 0
            return False
        y = w[:len(w) - len(x)]
        u = x + y        # x (y x)^e  =  (x y)^e x
        res = word_run(ctx.T, cfg.state, u, True)
        if not res: return False
        side, st, nw, steps = res
        if side != 'R' or st != cfg.state: return False
        log('    chain %s> (%s)^{%r} -> (%s)^{%r} %s>' % ('ABCDEF'[st], u, e, nw, e, 'ABCDEF'[st]))
        cfg.R[0:k+1] = [(ch, Lin(1)) for ch in x]
        cfg.L.append((nw, e))
        if ge(e, 1, ctx.bounds): ctx.positive = True
        return True
    else:
        k = 0
        n = len(cfg.L)
        while k < n and is_concrete(cfg.L[n-1-k]): k += 1
        if k >= n or k > 12: return False
        w, e = cfg.L[n-1-k]
        if e.is_const(): return False
        x = ''.join(it[0] for it in cfg.L[n-k:])
        if len(x) > len(w) or not w.startswith(x):
            return False
        y = w[len(x):]
        u = y + x        # (x y)^e x = x (y x)^e
        res = word_run(ctx.T, cfg.state, u, False)
        if not res: return False
        side, st, nw, steps = res
        if side != 'L' or st != cfg.state: return False
        log('    chain (%s)^{%r} <%s -> <%s (%s)^{%r}' % (u, e, 'ABCDEF'[st], 'ABCDEF'[st], nw, e))
        del cfg.L[n-1-k:]
        cfg.L.extend((ch, Lin(1)) for ch in x)
        cfg.R.insert(0, (nw, e))
        if ge(e, 1, ctx.bounds): ctx.positive = True
        return True

# ----------------------------------------------------------------------------- matching
def match_side(pat, cur, sigma, ctx_bounds, rev):
    """Match pattern side `pat` (ordered from the head outward) against current side `cur`
    (same order).  Pattern exponents are of the form v+c (single variable, coefficient 1) or
    constant (concrete).  Yields (sigma, rest_of_cur) for each way of matching.  `cur` items may
    be split (peeled) when the pattern needs concrete symbols and the current exponent is
    provably >= 1."""
    if not pat:
        yield sigma, cur
        return
    pw, pe = pat[0]
    if is_concrete((pw, pe)):
        if not cur: return
        cw, ce = cur[0]
        if is_concrete((cw, ce)):
            if cw == pw:
                yield from match_side(pat[1:], cur[1:], sigma, ctx_bounds, rev)
            return
        # symbolic current token: peel one copy if provably present
        if ge(ce, 1, ctx_bounds):
            word_from_head = cw[::-1] if rev else cw
            newcur = [(ch, Lin(1)) for ch in word_from_head] + [(cw, ce - 1)] + cur[1:]
            yield from match_side(pat, newcur, sigma, ctx_bounds, rev)
        return
    # symbolic pattern token (pw, pe): pe = v + c
    if len(pe.k) != 1 or list(pe.k.values())[0] != 1:
        raise CheckError('pattern exponent %r must be var+const' % pe)
    v = list(pe.k)[0]
    c = pe.c
    w_dir = pw[::-1] if rev else pw
    # enumerate consumption prefixes: list of (count Lin, rest)
    options = []
    count = Lin(0)
    rest = list(cur)
    options.append((count, list(rest)))
    while True:
        if rest and not is_concrete(rest[0]) and rest[0][0] == pw:
            count = count + rest[0][1]; rest = rest[1:]
            options.append((count, list(rest)))
            continue
        L = len(pw)
        if len(rest) >= L and all(is_concrete(x) for x in rest[:L]) and ''.join(x[0] for x in rest[:L]) == w_dir:
            count = count + 1; rest = rest[L:]
            options.append((count, list(rest)))
            continue
        break
    for count, rest in reversed(options):
        val = count - c
        if v in sigma:
            if sigma[v] != val: continue
        s2 = dict(sigma); s2[v] = val
        yield from match_side(pat[1:], rest, s2, ctx_bounds, rev)
def reorient(cfg, head, bounds):
    """Same configuration, other head notation:  L x <S R  ==  L S> x R  (x = symbol under head).
    Returns a new Config or None if the symbol under the head is not provably determined."""
    c = cfg.copy()
    if c.head == head: return c
    ctx = Ctx(None, [], bounds, 0)
    try:
        if c.head == '<':
            a = peel_left(c, ctx)
            if c.L: c.L.pop()
            c.R.insert(0, (str(a), Lin(1)))
        else:
            a = peel_right(c, ctx)
            if c.R: c.R.pop(0)
            c.L.append((str(a), Lin(1)))
    except (NeedSplit, CheckError):
        return None
    c.head = head
    return c.canon(bounds)

def match_config(pat, pbounds, cur, ctx_bounds):
    """Match pattern Config (with its own variables/bounds) against current Config.  Returns
    (sigma, restL, restR) or None.  Sides of a closed pattern must consume everything."""
    if pat.state != cur.state: return None
    if pat.head != cur.head:
        cur = reorient(cur, pat.head, ctx_bounds)
        if cur is None: return None
    if pat.Lc and not cur.Lc: return None
    if pat.Rc and not cur.Rc: return None
    patL = list(reversed(pat.L)); curL = list(reversed(cur.L))
    patR = list(pat.R); curR = list(cur.R)
    left_opts = list(match_side(patL, curL, {}, ctx_bounds, True))
    for sigma, restL in left_opts:
        if pat.Lc and not side_is_blank(restL): continue
        for sigma2, restR in match_side(patR, curR, sigma, ctx_bounds, False):
            if pat.Rc and not side_is_blank(restR): continue
            # bounds
            ok = True
            for v, lb in pbounds.items():
                if v not in sigma2: ok = False; break
                if not ge(sigma2[v], lb, ctx_bounds): ok = False; break
            if ok:
                return sigma2, list(reversed(restL)), restR
    return None

def side_is_blank(items):
    return all(w.strip('0') == '' for w, e in items)

# ----------------------------------------------------------------------------- lemmas
class Lemma:
    def __init__(self, name, d):
        self.name = name
        self.bounds = {v: int(b) for v, b in d.get('vars', {}).items()}
        self.lhs = parse_config(d['lhs']).canon(self.bounds)
        self.rhs = parse_config(d['rhs']).canon(self.bounds)
        self.induction = d.get('induction')  # variable name or None
        self.uses = d.get('uses', [])
        self.proven = False
        self.positive = False
        for side in (self.rhs.L, self.rhs.R):
            for w, e in side:
                if not e.vars() <= set(self.bounds): raise CheckError('lemma %s: rhs uses unknown var' % name)
        if self.lhs.Lc != self.rhs.Lc or self.lhs.Rc != self.rhs.Rc:
            raise CheckError('lemma %s: lhs/rhs window edges differ' % name)

def try_lemmas(cfg, ctx):
    for lem, ih in ctx.lemmas:
        lb = dict(lem.bounds)
        m = match_config(lem.lhs, lb, cfg, ctx.bounds)
        if m is None: continue
        sigma, restL, restR = m
        if ih is not None:
            # induction hypothesis: only for strictly smaller values of the induction variable
            iv, limit = ih  # need sigma[iv] <= limit - 1, i.e. limit - 1 - sigma[iv] >= 0
            if not ge(limit - 1 - sigma[iv], 0, ctx.bounds):
                continue
        rhs = lem.rhs.copy().subst(sigma)
        log('    apply lemma %s with %s' % (lem.name, {k: repr(v) for k, v in sigma.items()}))
        cfg.L = restL + rhs.L
        cfg.R = rhs.R + restR
        cfg.state, cfg.head = rhs.state, rhs.head
        if lem.positive: ctx.positive = True
        return True
    return False

# ----------------------------------------------------------------------------- driver
def subst_extra(extra, s):
    if extra is None: return None
    return extra.subst(s)

class Extra:
    """data that must follow case-split substitutions: lemma goal + induction limit"""
    def __init__(self, goal=None, limit=None):
        self.goal, self.limit = goal, limit
    def subst(self, s):
        return Extra(self.goal.copy().subst(s) if self.goal is not None else None,
                     self.limit.subst(s) if self.limit is not None else None)

def prove_lemma(T, lem, all_lemmas, budget):
    used = [all_lemmas[u] for u in lem.uses]
    for u in used:
        if not u.proven: raise CheckError('lemma %s uses unproven lemma %s' % (lem.name, u.name))
    def goal_fn(cfg, bnds, pos, extra):
        g = extra.goal.copy().canon(bnds)
        return cfg == g and ('pos' if pos else 'zero')
    cases = []
    if lem.induction is None:
        cases.append(('direct', dict(lem.bounds), lem.lhs.copy(), Extra(lem.rhs.copy(), None), False))
    else:
        iv = lem.induction
        lb = lem.bounds[iv]
        b0 = dict(lem.bounds); del b0[iv]
        s0 = {iv: Lin(lb)}
        cases.append(('base %s=%d' % (iv, lb), b0, lem.lhs.copy().subst(s0), Extra(lem.rhs.copy().subst(s0), None), False))
        b1 = dict(lem.bounds); b1[iv] = lb + 1
        cases.append(('step %s>=%d' % (iv, lb + 1), b1, lem.lhs.copy(), Extra(lem.rhs.copy(), Lin.var(iv)), True))
    allpos = True
    for name, bnds, start, extra, use_ih in cases:
        def lem_list(bn, ex, use_ih=use_ih):
            L = [(u, None) for u in used]
            if use_ih: L.append((lem, (lem.induction, ex.limit)))
            return L
        res = run_symbolic_extra(T, start, bnds, goal_fn, lem_list, budget, extra)
        for hist, g in res:
            if g != 'pos': allpos = False
        log('lemma %s case %s: %d branch(es) ok' % (lem.name, name, len(res)))
    lem.proven = True
    lem.positive = allpos
    return True

def run_symbolic_extra(T, start, bounds, goal_fn, lemmas_fn, budget, extra):
    # wrapper so that `extra` (goal / induction limit) is threaded through case splits
    results = []
    stack = [(start.copy().canon(bounds), dict(bounds), [], False, extra)]
    while stack:
        cfg, bnds, hist, pos, ex = stack.pop()
        ctx = Ctx(T, lemmas_fn(bnds, ex), bnds, budget)
        ctx.positive = pos
        steps = 0
        while True:
            g = goal_fn(cfg, bnds, ctx.positive, ex)
            if g:
                results.append((hist, g)); break
            if steps > budget:
                raise CheckError('step budget exhausted in branch %s at %r' % (hist, cfg))
            try:
                # try_lemmas / try_chain only modify cfg when they succeed; single_step may first
                # split a provably non-empty token (a sound rewrite) before raising NeedSplit.
                if not (try_lemmas(cfg, ctx) or try_chain(cfg, ctx)):
                    single_step(cfg, ctx)
                cfg.canon_local(bnds)
                steps += 1
                log('  [%d] %r' % (steps, cfg))
            except NeedSplit as nsp:
                e = nsp.expr
                vs = sorted(v for v in e.vars() if e.k[v] > 0)
                if not vs: raise CheckError('cannot split on %r at %r' % (e, cfg))
                v = vs[0]
                if len(hist) > 16: raise CheckError('case split depth exceeded at %r' % cfg)
                lb = bnds[v]
                s = {v: Lin(lb)}
                b1 = {k: x for k, x in bnds.items() if k != v}
                stack.append((cfg.copy().subst(s).canon(b1), b1, hist + ['%s=%d' % (v, lb)], ctx.positive,
                              ex.subst(s) if ex is not None else None))
                b2 = dict(bnds); b2[v] = lb + 1
                stack.append((cfg.copy().canon(b2), b2, hist + ['%s>=%d' % (v, lb + 1)], ctx.positive, ex))
                log('  split on %s (lb %d) at %r' % (v, lb, cfg))
                break
    return results

# ----------------------------------------------------------------------------- direct simulation (base case)
def direct(T, steps):
    tape = {}
    pos = 0; st = 0
    for t in range(steps):
        a = tape.get(pos, 0)
        tr = T[(st, a)]
        if tr is None: raise CheckError('machine halts at step %d during base simulation' % t)
        b, d, ns = tr
        tape[pos] = b
        pos += 1 if d == 'R' else -1
        st = ns
    lo = min(list(tape) + [pos]); hi = max(list(tape) + [pos])
    L = [(str(tape.get(i, 0)), Lin(1)) for i in range(lo, pos)]
    R = [(str(tape.get(i, 0)), Lin(1)) for i in range(pos, hi + 1)]
    return Config(L, True, st, '>', R, True)

# ----------------------------------------------------------------------------- main
def check(cert):
    T = parse_machine(cert['machine'])
    budget = int(cert.get('budget', 200000))
    lemmas = {}
    for name, d in cert.get('lemmas', {}).items():
        lemmas[name] = Lemma(name, d)
    for name in cert.get('lemma_order', list(lemmas)):
        prove_lemma(T, lemmas[name], lemmas, budget)
        print('lemma %-12s PROVEN%s' % (name, ' (by induction on %s)' % lemmas[name].induction if lemmas[name].induction else ''))
    fams = {}
    for name, d in cert['families'].items():
        fb = {v: int(b) for v, b in d.get('vars', {}).items()}
        fams[name] = (parse_config(d['config']).canon(fb), fb, d.get('uses', []))
        cfg = fams[name][0]
        if not (cfg.Lc and cfg.Rc): raise CheckError('family %s must be a full tape ($ ... $)' % name)
    # base case
    c0 = direct(T, int(cert['base_steps'])).canon({})
    hit = None
    for name, (pat, pb, _) in fams.items():
        m = match_config(pat, pb, c0, {})
        if m: hit = (name, m[0]); break
    if not hit: raise CheckError('base configuration %r matches no family' % c0)
    print('base: after %d steps: %r  = %s%s' % (int(cert['base_steps']), c0, hit[0], {k: repr(v) for k, v in hit[1].items()}))
    # closure
    for name, (pat, pb, uses) in fams.items():
        for u in uses:
            if not lemmas[u].proven: raise CheckError('family %s uses unproven lemma %s' % (name, u))
        edge_mode = cert.get('goal_mode', 'any') == 'edge'
        def goal_fn(cfg, bnds, pos, extra):
            if not pos: return None
            at_edge = (cfg.head == '>' and not cfg.R and cfg.Rc) or (cfg.head == '<' and not cfg.L and cfg.Lc)
            if edge_mode and not at_edge: return None
            for n2, (p2, b2, _) in fams.items():
                m = match_config(p2, b2, cfg, bnds)
                if m: return (n2, m[0])
            if edge_mode:
                raise Unmatched(cfg.copy(), dict(bnds), name)
            return None
        def lem_list(bn, ex, uses=uses):
            return [(lemmas[u], None) for u in uses]
        res = run_symbolic_extra(T, pat.copy(), dict(pb), goal_fn, lem_list, budget, None)
        for hist, (n2, sig) in res:
            print('family %s [%s] -> %s %s' % (name, ','.join(hist) or 'all', n2, {k: repr(v) for k, v in sig.items()}))
    print('RESULT: NONHALT certificate verified for', cert['machine'])
    return True

if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    VERBOSE = '-v' in sys.argv
    cert = json.load(open(args[0]))
    try:
        check(cert)
    except CheckError as e:
        print('CHECK FAILED:', e)
        sys.exit(1)
