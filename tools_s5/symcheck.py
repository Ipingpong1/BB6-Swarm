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

class HaltReached(CheckError):
    pass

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
        if tr is None: raise HaltReached('reaches undefined (halting) transition %s%d at %r' % ('ABCDEF'[cfg.state], a, cfg))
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
        if tr is None: raise HaltReached('reaches undefined (halting) transition %s%d at %r' % ('ABCDEF'[cfg.state], a, cfg))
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
    (same order).  Pattern exponents are affine in the pattern variables (solved left to right,
    at most one new unknown per token, exact division) or constant (concrete).  Yields (sigma, rest_of_cur) for each way of matching.  `cur` items may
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
    # symbolic pattern token (pw, pe), pe affine in pattern variables.  After substituting the
    # already-solved variables at most one unknown may remain; it is solved exactly (division
    # must be exact as an affine expression), otherwise this token cannot be matched.
    unknown = [x for x in pe.vars() if x not in sigma]
    if len(unknown) > 1:
        return
    w_dir = pw[::-1] if rev else pw
    # enumerate consumption prefixes: list of (count Lin, rest)
    options = []
    count = Lin(0)
    rest = list(cur)
    options.append((count, list(rest)))
    target = pe.subst(sigma) if not unknown else None
    while True:
        if rest and not is_concrete(rest[0]) and rest[0][0] == pw:
            # partial consumption: if the required count is already known and this token provably
            # holds at least the remaining amount, split it:  (w)^e = (w)^need (w)^(e-need)
            if target is not None:
                need = target - count
                if ge(need, 0, ctx_bounds) and ge(rest[0][1] - need, 0, ctx_bounds) and not (rest[0][1] - need).is_const():
                    options.append((target, [(pw, rest[0][1] - need)] + rest[1:]))
            count = count + rest[0][1]; rest = rest[1:]
            options.append((count, list(rest)))
            continue
        L = len(pw)
        # assemble one copy of the word from the head side; a symbolic token met on the way is
        # peeled (w)^e = w (w)^(e-1) when e >= 1 is provable (sound identity rewrite)
        tmp = list(rest); got = ''
        while len(got) < L and tmp:
            if is_concrete(tmp[0]):
                got += tmp[0][0]; tmp = tmp[1:]
            elif ge(tmp[0][1], 1, ctx_bounds) and len(got) > 0:
                cw, ce = tmp[0]
                tmp = [(ch, Lin(1)) for ch in (cw[::-1] if rev else cw)] + [(cw, ce - 1)] + tmp[1:]
            else:
                break
        if got == w_dir:
            count = count + 1; rest = tmp
            options.append((count, list(rest)))
            continue
        break
    for count, rest in reversed(options):
        if not unknown:
            if pe.subst(sigma) != count: continue
            yield from match_side(pat[1:], rest, sigma, ctx_bounds, rev)
            continue
        v = unknown[0]
        a = pe.k[v]
        known = Lin(pe.c, {x: y for x, y in pe.k.items() if x != v}).subst(sigma)
        num = count - known
        if a <= 0 or num.c % a or any(y % a for y in num.k.values()):
            continue
        val = Lin(num.c // a, {x: y // a for x, y in num.k.items()})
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
    """First match of pattern Config (own variables/bounds) against current Config, or None."""
    for m in iter_matches(pat, pbounds, cur, ctx_bounds):
        return m
    return None

def iter_matches(pat, pbounds, cur, ctx_bounds):
    """All matches (sigma, restL, restR).  Sides of a closed pattern must consume everything."""
    if pat.state != cur.state: return
    if pat.head != cur.head:
        cur = reorient(cur, pat.head, ctx_bounds)
        if cur is None: return
    if pat.Lc and not cur.Lc: return
    if pat.Rc and not cur.Rc: return
    patL = list(reversed(pat.L)); curL = list(reversed(cur.L))
    patR = list(pat.R); curR = list(cur.R)
    def bounds_ok(sg):
        for v, lb in pbounds.items():
            if v not in sg or not ge(sg[v], lb, ctx_bounds): return False
        return True
    # order 1: left side first, then right side
    for sigma, restL in list(match_side(patL, curL, {}, ctx_bounds, True)):
        if pat.Lc and not side_is_blank(restL): continue
        for sigma2, restR in match_side(patR, curR, sigma, ctx_bounds, False):
            if pat.Rc and not side_is_blank(restR): continue
            if bounds_ok(sigma2):
                yield sigma2, list(reversed(restL)), restR
    # order 2: right side first (variables may only be solvable from the right)
    for sigma, restR in list(match_side(patR, curR, {}, ctx_bounds, False)):
        if pat.Rc and not side_is_blank(restR): continue
        for sigma2, restL in match_side(patL, curL, sigma, ctx_bounds, True):
            if pat.Lc and not side_is_blank(restL): continue
            if bounds_ok(sigma2):
                yield sigma2, list(reversed(restL)), restR

def side_is_blank(items):
    return all(w.strip('0') == '' for w, e in items)

# ----------------------------------------------------------------------------- lemmas
class Lemma:
    def __init__(self, name, d):
        self.name = name
        self.bounds = {v: int(b) for v, b in d.get('vars', {}).items()}
        self.kind = 'halts' if d.get('halts') else 'rule'
        self.lhs = parse_config(d['lhs']).canon(self.bounds)
        self.rhs = parse_config(d['rhs'] if 'rhs' in d else d['lhs']).canon(self.bounds)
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
      for m in iter_matches(lem.lhs, lb, cfg, ctx.bounds):
        sigma, restL, restR = m
        if ih is not None:
            # induction hypothesis: only for strictly smaller values of the induction variable
            iv, limit = ih  # need sigma[iv] <= limit - 1, i.e. limit - 1 - sigma[iv] >= 0
            if not ge(limit - 1 - sigma[iv], 0, ctx.bounds):
                continue
        rhs = lem.rhs.copy().subst(sigma)
        newL, newR = restL + rhs.L, rhs.R + restR
        before = cfg.copy().canon(ctx.bounds)
        after = Config(newL, cfg.Lc, rhs.state, rhs.head, newR, cfg.Rc).canon(ctx.bounds)
        if after == before:
            continue      # a zero-step instance (e.g. an induction base) would loop forever
        log('    apply lemma %s with %s' % (lem.name, {k: repr(v) for k, v in sigma.items()}))
        cfg.L, cfg.R, cfg.state, cfg.head = after.L, after.R, after.state, after.head
        if lem.positive: ctx.positive = True
        return True
    return False

# ----------------------------------------------------------------------------- acceleration
# Optional (certificate option "accelerate": true).  During symbolic execution, if the current
# configuration has the same *shape* as an earlier one in the same branch and every exponent
# coordinate changed by an integer constant d_i, the checker
#   (1) builds P(y): the current configuration with each changed coordinate replaced by a fresh
#       variable y_i (bound b_i = provable minimum of the current value, and b_i >= -d_i if d_i < 0;
#       all other variables keep the current branch bounds),
#   (2) PROVES the rule  P(y) ==> P(y + d)  (>= 1 step) for all such y by the same symbolic
#       execution (case splits allowed; every branch must reach exactly P(y+d)),
#   (3) if some d_i < 0: applies the rule t times in one go, t = min_i (floor((z_i - b_i)/|d_i|)+1)
#       over decreasing coordinates (z = current values, b = rule bounds), which is valid by
#       induction on the number of applications (before each application all decreasing
#       coordinates are still >= b_i, increasing ones only grew).  The floor is computed exactly:
#       if the residue of z_i - b_i mod |d_i| is not determined, the checker case-splits a
#       variable v into v = q u + r (r = 0..q-1), which covers all values of v.  The minimum must
#       be provable (otherwise no acceleration).
#       if no d_i < 0: the rule applies forever, i.e. the machine provably never halts from here;
#       the branch is closed with result 'INFINITE'.
ACCEL = {'on': False, 'depth': 0, 'maxdepth': 2, 'fresh': 0, 'rule_splits': 6, 'rule_budget': 1500}

class NeedResidue(Exception):
    def __init__(self, var, q):
        self.var, self.q = var, q

def compress_word(s, maxblk=4):
    out = []; i = 0
    while i < len(s):
        best = (1, 1, s[i])
        for L in range(1, maxblk + 1):
            blk = s[i:i+L]
            if len(blk) < L: break
            c = 1
            while s[i + c*L: i + (c+1)*L] == blk: c += 1
            if c >= 2 and c * L > best[0]: best = (c * L, c, blk)
        cov, c, blk = best
        out.append((blk, c)); i += cov
    return out

def side_tokens(items, maxblk=4):
    """side items -> list of (word, int | Lin): concrete runs re-blocked greedily"""
    out = []; buf = ''
    for w, e in items:
        if is_concrete((w, e)):
            buf += w
        else:
            if buf: out.extend(compress_word(buf, maxblk)); buf = ''
            out.append((w, e))
    if buf: out.extend(compress_word(buf, maxblk))
    return out

def shape_of(cfg):
    tL = side_tokens(cfg.L); tR = side_tokens(cfg.R)
    isc = lambda e: (not isinstance(e, int)) or e >= 2
    key = (cfg.state, cfg.head, cfg.Lc, cfg.Rc,
           tuple((w, 'E' if isc(e) else e) for w, e in tL), tuple((w, 'E' if isc(e) else e) for w, e in tR))
    exps = [(e if not isinstance(e, int) else Lin(e)) for w, e in tL + tR if isc(e)]
    return key, tL, tR, exps

def build_from_tokens(cfg, tL, tR, newexp):
    """newexp: list (same order as shape_of exps) of Lin; returns Config"""
    it = iter(newexp)
    isc = lambda e: (not isinstance(e, int)) or e >= 2
    def side(toks):
        out = []
        for w, e in toks:
            if isc(e): out.append((w, next(it)))
            else:
                for _ in range(e):
                    for ch in w: out.append((ch, Lin(1)))
        return out
    L = side(tL); R = side(tR)
    return Config(L, cfg.Lc, cfg.state, cfg.head, R, cfg.Rc)

def floor_div(e, q, bounds):
    """exact floor(e/q) for e provably >= 0, or raise NeedResidue"""
    if q == 1: return e
    bad = [v for v, x in e.k.items() if x % q]
    if bad:
        raise NeedResidue(sorted(bad)[0], q)
    r = e.c % q
    return Lin((e.c - r) // q, {v: x // q for v, x in e.k.items()})

def try_accelerate(cfg, bnds, seen, failed, ctx, lemmas_fn, budget, ex=None):
    """returns ('ACCEL', newcfg) | ('INFINITE', None) | None ; may raise NeedResidue"""
    key, tL, tR, exps = shape_of(cfg)
    if key in failed: return None
    prev = seen.get(key)
    seen[key] = exps
    if prev is None or len(prev) != len(exps): return None
    d = [e - p for e, p in zip(exps, prev)]
    if not all(x.is_const() for x in d): return None
    d = [x.c for x in d]
    if not any(d): return None
    if ACCEL['depth'] >= ACCEL['maxdepth']: return None
    # (1) rule pattern
    ys = []
    rb = dict(bnds)
    pat = []
    for i, (e, di) in enumerate(zip(exps, d)):
        if di == 0:
            pat.append(e); ys.append(None)
        else:
            ACCEL['fresh'] += 1
            y = '_y%d' % ACCEL['fresh']
            # rule bound: the provable minimum of the current value (so the rule applies here),
            # but at least |d_i| for decreasing coordinates
            m = e.c + sum(x * bnds[v] for v, x in e.k.items()) if all(x >= 0 for x in e.k.values()) else None
            if m is None: return None
            ys.append(y); rb[y] = max(m, -di if di < 0 else 0)
            pat.append(Lin.var(y))
    P = build_from_tokens(cfg, tL, tR, pat).canon(rb)
    Pd = build_from_tokens(cfg, tL, tR, [p + di for p, di in zip(pat, d)]).canon(rb)
    # (2) prove the rule
    def goal_fn(c, bn, pos, ex):
        g = ex.goal.copy().canon(bn)
        return c == g and ('pos' if pos else 'zero')
    ACCEL['depth'] += 1
    try:
        res = run_symbolic_extra(ctx.T, P, rb, goal_fn, lemmas_fn, min(budget, ACCEL['rule_budget']), Extra(Pd, ex.limit if ex is not None else None), ACCEL['rule_splits'])
        ok = all(g == 'pos' for _, g in res)
    except CheckError:
        ok = False
    finally:
        ACCEL['depth'] -= 1
    if not ok:
        failed.add(key); return None
    log('    rule proven: %r  ==>  %r' % (P, Pd))
    dec = [i for i, di in enumerate(d) if di < 0]
    if not dec:
        return ('INFINITE', None)
    # (3) number of applications
    ts = []
    for i in dec:
        q = -d[i]; b = rb[ys[i]]
        z = exps[i] - b
        if not ge(z, 0, bnds):
            failed.add(key); return None
        ts.append(floor_div(z, q, bnds) + 1)
    tmin = None
    for t in ts:
        if all(ge(u - t, 0, bnds) for u in ts):
            tmin = t; break
    if tmin is None:
        failed.add(key); return None
    newexp = [e + tmin.scale(di) for e, di in zip(exps, d)]
    nc = build_from_tokens(cfg, tL, tR, newexp).canon(bnds)
    log('    accelerated x(%r): %r' % (tmin, nc))
    return ('ACCEL', nc)

# ----------------------------------------------------------------------------- driver
def subst_seen(seen, s):
    return {k: [e.subst(s) for e in v] for k, v in seen.items()}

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

def prove_halts(T, lem, all_lemmas, budget):
    """lemma kind 'halts': from every instance of lhs the machine halts (every branch reaches an
    undefined transition).  Used only to document reductions, never for NONHALT claims."""
    used = [all_lemmas[u] for u in lem.uses]
    res = run_symbolic_extra(T, lem.lhs.copy(), dict(lem.bounds), lambda *a: None,
                             lambda bn, ex: [(u, None) for u in used], budget, None, halt_ok=True)
    if not all(g == 'HALT' for _, g in res): raise CheckError('halts-lemma %s: a branch did not halt' % lem.name)
    lem.proven = False   # never usable as a rewriting lemma
    return True

def prove_lemma(T, lem, all_lemmas, budget):
    if lem.kind == 'halts':
        return prove_halts(T, lem, all_lemmas, budget)
    used = [all_lemmas[u] for u in lem.uses]
    for u in used:
        if not u.proven: raise CheckError('lemma %s uses unproven lemma %s' % (lem.name, u.name))
    def goal_fn(cfg, bnds, pos, extra):
        g = extra.goal.copy().canon(bnds)
        c = cfg if cfg.head == g.head else reorient(cfg, g.head, bnds)   # same configuration, other notation
        return c is not None and c == g and ('pos' if pos else 'zero')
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

def run_symbolic_extra(T, start, bounds, goal_fn, lemmas_fn, budget, extra, max_splits=16, halt_ok=False):
    # wrapper so that `extra` (goal / induction limit) is threaded through case splits
    results = []
    stack = [(start.copy().canon(bounds), dict(bounds), [], False, extra, {})]
    failed = set()
    while stack:
        cfg, bnds, hist, pos, ex, seen = stack.pop()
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
                if ACCEL['on']:
                    cfg.canon(bnds)
                    a = try_accelerate(cfg, bnds, seen, failed, ctx, lemmas_fn, budget, ex)
                    if a is not None:
                        if a[0] == 'INFINITE':
                            results.append((hist, 'INFINITE')); break
                        cfg = a[1]; ctx.positive = True; seen = {}
                        steps += 1
                        continue
                if not (try_lemmas(cfg, ctx) or try_chain(cfg, ctx)):
                    single_step(cfg, ctx)
                cfg.canon_local(bnds)
                steps += 1
                log('  [%d] %r' % (steps, cfg))
            except HaltReached:
                if not halt_ok: raise
                results.append((hist, 'HALT')); break
            except NeedResidue as nr:
                v, q = nr.var, nr.q
                if len(hist) > max_splits: raise CheckError('case split depth exceeded at %r' % cfg)
                lb = bnds[v]
                for r in range(q):
                    ACCEL['fresh'] += 1
                    u = '%s_%d' % (v.split('_')[0], ACCEL['fresh'])
                    s_ = {v: Lin(r, {u: q})}
                    b1 = {k: x for k, x in bnds.items() if k != v}
                    b1[u] = max(0, -((r - lb) // q))   # smallest u with q*u + r >= lb
                    stack.append((cfg.copy().subst(s_).canon(b1), b1, hist + ['%s=%d*%s+%d' % (v, q, u, r)],
                                  ctx.positive, ex.subst(s_) if ex is not None else None, subst_seen(seen, s_)))
                log('  residue split %s mod %d at %r' % (v, q, cfg))
                break
            except NeedSplit as nsp:
                e = nsp.expr
                vs = sorted(v for v in e.vars() if e.k[v] > 0)
                if not vs: raise CheckError('cannot split on %r at %r' % (e, cfg))
                v = vs[0]
                if len(hist) > max_splits: raise CheckError('case split depth exceeded at %r' % cfg)
                lb = bnds[v]
                s = {v: Lin(lb)}
                b1 = {k: x for k, x in bnds.items() if k != v}
                stack.append((cfg.copy().subst(s).canon(b1), b1, hist + ['%s=%d' % (v, lb)], ctx.positive,
                              ex.subst(s) if ex is not None else None, subst_seen(seen, s)))
                b2 = dict(bnds); b2[v] = lb + 1
                stack.append((cfg.copy().canon(b2), b2, hist + ['%s>=%d' % (v, lb + 1)], ctx.positive, ex, dict(seen)))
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
    ACCEL['on'] = bool(cert.get('accelerate', False))
    T = parse_machine(cert['machine'])
    budget = int(cert.get('budget', 200000))
    lemmas = {}
    for name, d in cert.get('lemmas', {}).items():
        lemmas[name] = Lemma(name, d)
    for name in cert.get('lemma_order', list(lemmas)):
        prove_lemma(T, lemmas[name], lemmas, budget)
        print('lemma %-12s %s%s' % (name, 'PROVEN (machine HALTS from every instance)' if lemmas[name].kind == 'halts' else 'PROVEN', ' (by induction on %s)' % lemmas[name].induction if lemmas[name].induction else ''))
    if 'families' not in cert:
        print('RESULT: all %d lemma(s) proven (no family claim in this certificate)' % len(lemmas))
        return True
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
        for hist, g in res:
            if g == 'INFINITE':
                print('family %s [%s] -> runs forever (proven repeating rule with non-negative deltas)' % (name, ','.join(hist) or 'all'))
                continue
            n2, sig = g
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
