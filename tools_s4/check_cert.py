#!/usr/bin/env python3
"""
Independent checker for s4-acceleration certificates (HALT or NONHALT-by-infinite-rule).

It does NOT import the prover (accel.py). Everything is re-implemented here, deliberately
simply:

  1. Base TM semantics: 2 symbols, format "1RB1RF_...", "---" = halting (undefined) transition.
     The halting transition counts as one step (busy-beaver convention).
  2. Macro machine with block size k: a macro transition (q, d, block) is computed by directly
     simulating the base TM inside the k cells of the block, entered from the left (d=R) or
     from the right (d=L), until the head leaves the block.
  3. A rule (certificate entry) says: for ALL integers y_v >= 0,
         window(counts y_v + min_v)  --(loops)-->  window(counts y_v + min_v + diff_v)
     where the window is a list of blocks nearest-to-head first on each side, with fixed counts
     or variable counts, and the rest of the tape is arbitrary and never read.
     The checker proves each rule by SYMBOLIC simulation for exactly `loops` loops:
       - counts are affine expressions in the y's; a block can be "peeled" (one copy read)
         only if its count is provably >= 1 (all coefficients >= 0 and constant >= 1);
       - a macro transition that keeps state and direction crosses the whole block at once
         (chain step; valid for every count by induction);
       - reading past the window is a failure (so the rule cannot depend on the rest of tape);
       - at loop indices listed in the rule's `script`, an EARLIER, already-verified rule is
         applied symbolically, the maximal number of times n (n must be an affine expression,
         computed here), its conditions being proved for all y.
     Then the final window must equal the claimed one exactly.
     Steps: the number of base steps is tracked as a polynomial (Fractions) and the sum over n
     applications is computed with Newton forward differences (independent of the prover's
     Faulhaber code).
  4. Main run: direct simulation for the initial segment, conversion to blocks, then a macro
     simulation that at every loop applies the first verified rule that matches (maximal number
     of times), otherwise does a macro step. Any order of applying valid rules is sound, since
     the TM is deterministic and every rule application is an exact statement about the TM.
     If the base TM's halting transition is reached, HALT is proven and the exact step count and
     number of ones are reported. If a verified rule with no decreasing count matches, the
     configuration repeats that rule forever: NONHALT.

Usage: python3 check_cert.py cert.json [max_loops]
"""
import sys, json, math
from fractions import Fraction
sys.set_int_max_str_digits(0)

INF = 'inf'

# ------------------------------------------------------------ base machine

def parse(tmstr):
    tm = []
    for row in tmstr.split('_'):
        tr = []
        for i in range(0, 6, 3):
            t = row[i:i + 3]
            if '-' in t or t[2] == 'Z':
                tr.append(None)
            else:
                tr.append((int(t[0]), 1 if t[1] == 'R' else -1, 'ABCDEFGH'.index(t[2])))
        tm.append(tr)
    return tm


class MacroTM:
    def __init__(self, tm, k):
        self.tm, self.k, self.memo = tm, k, {}

    def go(self, q, d, block):
        """block: string of k '0'/'1' chars (cell order left->right). d: +1 entering from left.
        Returns ('HALT', newblock, steps) or ('MOVE', newblock, q', d', steps) or ('LOOP',)."""
        key = (q, d, block)
        if key in self.memo:
            return self.memo[key]
        cells = [int(c) for c in block]
        k = self.k
        p = 0 if d == 1 else k - 1
        steps = 0
        seen = set()
        while 0 <= p < k:
            st = (q, p, tuple(cells))
            if st in seen:
                res = ('LOOP',)
                self.memo[key] = res
                return res
            seen.add(st)
            t = self.tm[q][cells[p]]
            steps += 1
            if t is None:
                cells[p] = 1
                res = ('HALT', ''.join(map(str, cells)), steps)
                self.memo[key] = res
                return res
            w, mv, q = t
            cells[p] = w
            p += mv
        res = ('MOVE', ''.join(map(str, cells)), q, 1 if p == k else -1, steps)
        self.memo[key] = res
        return res

# ------------------------------------------------------------ linear expressions

class Lin:
    """c + sum a_v * y_v   (y_v >= 0 integers)"""
    def __init__(self, c=0, t=None):
        self.c = c
        self.t = {v: a for v, a in (t or {}).items() if a != 0}
    def __add__(self, o):
        if not isinstance(o, Lin): o = Lin(o)
        t = dict(self.t)
        for v, a in o.t.items(): t[v] = t.get(v, 0) + a
        return Lin(self.c + o.c, t)
    def scale(self, s):
        return Lin(self.c * s, {v: a * s for v, a in self.t.items()})
    def ge(self, m):
        """provably >= m for all y >= 0"""
        return all(a > 0 for a in self.t.values()) and self.c >= m
    def same(self, o):
        return self.c == o.c and self.t == o.t
    def isconst(self):
        return not self.t


class P:
    """polynomial over named vars, Fraction coefficients; monomial = tuple(sorted((v, e)))"""
    def __init__(self, m=None):
        self.m = {k: v for k, v in (m or {}).items() if v != 0}
    @staticmethod
    def c(x): return P({(): Fraction(x)})
    @staticmethod
    def lin(l):
        m = {(): Fraction(l.c)}
        for v, a in l.t.items(): m[((v, 1),)] = Fraction(a)
        return P(m)
    def __add__(self, o):
        m = dict(self.m)
        for k, v in o.m.items(): m[k] = m.get(k, 0) + v
        return P(m)
    def __mul__(self, o):
        m = {}
        for k1, v1 in self.m.items():
            for k2, v2 in o.m.items():
                d = dict(k1)
                for x, e in k2: d[x] = d.get(x, 0) + e
                k = tuple(sorted(d.items()))
                m[k] = m.get(k, 0) + v1 * v2
        return P(m)
    def sub(self, s):
        """s: var -> P"""
        out = P()
        for k, cf in self.m.items():
            term = P.c(cf)
            for x, e in k:
                base = s[x] if x in s else P({((x, 1),): Fraction(1)})
                for _ in range(e): term = term * base
            out = out + term
        return out
    def deg(self, x):
        return max([e for k in self.m for (v, e) in k if v == x], default=0)
    def value(self, env):
        tot = Fraction(0)
        for k, cf in self.m.items():
            t = cf
            for x, e in k: t *= Fraction(env[x]) ** e
            tot += t
        return tot


def sum_over(Pk, kv, n):
    """sum_{kv=0}^{n-1} Pk  via Newton forward differences; n is a P (or int)."""
    if not isinstance(n, P): n = P.c(n)
    D = Pk.deg(kv)
    vals = [Pk.sub({kv: P.c(i)}) for i in range(D + 1)]
    # forward differences at 0
    diffs = []
    cur = vals
    for j in range(D + 1):
        diffs.append(cur[0])
        cur = [cur[i + 1] + cur[i] * P.c(-1) for i in range(len(cur) - 1)]
    # sum_{k<n} P(k) = sum_j diffs[j] * C(n, j+1)
    out = P()
    for j, dj in enumerate(diffs):
        binom = P.c(1)
        for i in range(j + 1):
            binom = binom * (n + P.c(-i))
        binom = binom * P.c(Fraction(1, math.factorial(j + 1)))
        out = out + dj * binom
    return out

# ------------------------------------------------------------ symbolic tape ops

class Fail(Exception):
    pass


def cnt_lin(c):
    return c if isinstance(c, Lin) else Lin(c)


def push(stack, sym, n):
    if stack and stack[-1][0] == sym:
        a = stack[-1][1]
        if a == INF or n == INF:
            stack[-1][1] = INF
        elif isinstance(a, int) and isinstance(n, int):
            stack[-1][1] = a + n
        else:
            stack[-1][1] = cnt_lin(a) + cnt_lin(n)
    else:
        stack.append([sym, n])


def macro_step_sym(M, cfg):
    """cfg = [q, d, left(bottom->top), right(bottom->top)]; returns steps (P). Raises Fail."""
    q, d, left, right = cfg
    rd, wr = (right, left) if d == 1 else (left, right)
    if not rd:
        raise Fail('read past window')
    sym, c = rd[-1]
    r = M.go(q, d, sym)
    if r[0] != 'MOVE':
        raise Fail('halt/loop inside a rule')
    _, nb, nq, nd, s = r
    if nq == q and nd == d:
        if c == INF:
            raise Fail('infinite chain inside a rule')
        rd.pop()
        push(wr, nb, c)
        return P.lin(cnt_lin(c)) * P.c(s)
    if c != INF:
        if isinstance(c, Lin):
            if not c.ge(1):
                raise Fail('cannot peel a possibly empty block')
            rd[-1][1] = c + (-1)
        else:
            if c == 1: rd.pop()
            else: rd[-1][1] = c - 1
    push(wr if nd == d else rd, nb, 1)
    cfg[0], cfg[1] = nq, nd
    return P.c(s)


def apply_rule_sym(rule, cfg):
    """Apply verified rule (maximal number of times) to symbolic cfg. Returns steps P. Raises Fail."""
    q, d, left, right = cfg
    if (q, d) != (rule['q'], rule['d']):
        raise Fail('script: state mismatch')
    env = {}
    for side, stack in ((0, left), (1, right)):
        win = rule['win'][side]
        if len(win) > len(stack): raise Fail('script: window too large')
        for i, b in enumerate(win):
            sym, c = stack[-1 - i]
            if sym != b['sym']: raise Fail('script: symbol mismatch')
            if 'fixed' in b:
                if isinstance(c, Lin) or c != b['fixed']: raise Fail('script: fixed count mismatch')
            else:
                if c == INF: raise Fail('script: inf for var')
                c = cnt_lin(c)
                if not c.ge(b['min']): raise Fail('script: var below min')
                env[b['var']] = c + (-b['min'])
    dec = [(v, -dd) for v, dd in rule['diffs'].items() if dd < 0]
    if not dec:
        raise Fail('infinite rule inside a proof')
    n = None
    for v, dd in dec:
        e = env[v]
        if not all(a % dd == 0 for a in e.t.values()):
            raise Fail('number of applications not affine')
        nv = Lin(e.c // dd + 1, {x: a // dd for x, a in e.t.items()})
        if n is None: n = nv
        elif (nv + n.scale(-1)).ge(0): pass
        elif (n + nv.scale(-1)).ge(0): n = nv
        else: raise Fail('cannot order application counts')
    # steps: sum_{j<n} S(env + j*diff)
    J = '__j'
    s = {v: P.lin(env[v]) + P({((J, 1),): Fraction(rule['diffs'].get(v, 0))}) for v in env}
    steps = sum_over(rule['steps'].sub(s), J, P.lin(n))
    for side, stack in ((0, left), (1, right)):
        win = rule['win'][side]
        del stack[len(stack) - len(win):]
        for b in reversed(win):
            if 'fixed' in b:
                cnt = b['fixed']
            else:
                v = b['var']
                cnt = env[v] + b['min'] + n.scale(rule['diffs'].get(v, 0))
                if cnt.isconst():
                    cnt = cnt.c
                    if cnt < 0: raise Fail('negative count')
                    if cnt == 0: continue
                elif not all(a > 0 for a in cnt.t.values()) or cnt.c < 0:
                    raise Fail('count not provably >= 0')
            push(stack, b['sym'], cnt)
    return steps


def run_proof(M, rule, verified, start):
    """symbolically run rule['loops'] loops from window with start counts (dict var -> Lin)"""
    left = []; right = []
    for side, stack in ((0, left), (1, right)):
        for b in reversed(rule['win'][side]):
            if 'fixed' in b:
                stack.append([b['sym'], b['fixed']])
            else:
                stack.append([b['sym'], start[b['var']]])
    cfg = [rule['q'], rule['d'], left, right]
    script = {i: name for i, name in rule.get('script', [])}
    steps = P()
    for i in range(rule['loops']):
        if i in script:
            sub = verified.get(script[i])
            if sub is None:
                raise Fail('script references unverified/later rule %s' % script[i])
            steps = steps + (apply_general_sym(sub, cfg) if sub.get('general') else apply_rule_sym(sub, cfg))
        else:
            steps = steps + macro_step_sym(M, cfg)
    if (cfg[0], cfg[1]) != (rule['q'], rule['d']): raise Fail('end state mismatch')
    return cfg, steps


def verify_general(M, rule, verified):
    """General rule: start counts mod*y + min (y >= 0); end counts are claimed affine expressions."""
    if rule['loops'] < 1: raise Fail('loops < 1')
    start = {}
    for side in (0, 1):
        for b in rule['win'][side]:
            if 'var' in b:
                if b['mod'] < 1 or b['min'] < 0: raise Fail('bad mod/min')
                start[b['var']] = Lin(b['min'], {b['var']: b['mod']})
    cfg, steps = run_proof(M, rule, verified, start)
    for side, stack in ((0, cfg[2]), (1, cfg[3])):
        ew = rule['endwin'][side]
        if len(stack) != len(ew): raise Fail('end window size mismatch')
        for i, b in enumerate(ew):
            sym, c = stack[-1 - i]
            if sym != b['sym']: raise Fail('end symbol mismatch')
            if 'fixed' in b:
                if isinstance(c, Lin) or c != b['fixed']: raise Fail('end fixed count mismatch')
            else:
                e = b['expr']
                if not cnt_lin(c).same(e): raise Fail('end expression mismatch')
                if not (e.ge(0) or (e.isconst() and e.c >= 0)): raise Fail('end count not provably >= 0')
    rule['steps'] = steps
    return True


def apply_general_sym(rule, cfg):
    """Apply a verified general rule once to a symbolic configuration (counts must be provably of the
    form mod*y' + min with y' an affine expression with nonneg integer coefficients)."""
    q, d, left, right = cfg
    if (q, d) != (rule['q'], rule['d']): raise Fail('script: state mismatch')
    env = {}
    for side, stack in ((0, left), (1, right)):
        win = rule['win'][side]
        if len(win) > len(stack): raise Fail('script: window too large')
        for i, b in enumerate(win):
            sym, c = stack[-1 - i]
            if sym != b['sym']: raise Fail('script: symbol mismatch')
            if 'fixed' in b:
                if isinstance(c, Lin) or c != b['fixed']: raise Fail('script: fixed count mismatch')
            else:
                if c == INF: raise Fail('script: inf for var')
                e = cnt_lin(c) + (-b['min'])
                m = b['mod']
                if e.c < 0 or e.c % m or any(a < 0 or a % m for a in e.t.values()):
                    raise Fail('script: count not of the form mod*y+min')
                env[b['var']] = Lin(e.c // m, {x: a // m for x, a in e.t.items()})
    steps = rule['steps'].sub({v: P.lin(env[v]) for v in env})
    for side, stack in ((0, left), (1, right)):
        del stack[len(stack) - len(rule['win'][side]):]
        for b in reversed(rule['endwin'][side]):
            if 'fixed' in b:
                cnt = b['fixed']
            else:
                e = b['expr']
                cnt = Lin(e.c)
                for v, a in e.t.items(): cnt = cnt + env[v].scale(a)
                if cnt.isconst():
                    cnt = cnt.c
                    if cnt < 0: raise Fail('negative count')
                    if cnt == 0: continue
                elif not all(a > 0 for a in cnt.t.values()) or cnt.c < 0:
                    raise Fail('count not provably >= 0')
            push(stack, b['sym'], cnt)
    return steps


def verify_rule(M, rule, verified):
    if rule.get('general'):
        return verify_general(M, rule, verified)
    if rule['loops'] < 1: raise Fail('loops < 1')
    for v, dd in rule['diffs'].items():
        if dd < 0:
            mn = [b['min'] for side in (0, 1) for b in rule['win'][side] if b.get('var') == v][0]
            if mn + dd < 0: raise Fail('min too small for diff')
    left = []; right = []
    for side, stack in ((0, left), (1, right)):
        for b in reversed(rule['win'][side]):
            if 'fixed' in b:
                stack.append([b['sym'], b['fixed']])
            else:
                stack.append([b['sym'], Lin(b['min'], {b['var']: 1})])
    cfg = [rule['q'], rule['d'], left, right]
    script = {i: name for i, name in rule.get('script', [])}
    steps = P()
    for i in range(rule['loops']):
        if i in script:
            sub = verified.get(script[i])
            if sub is None:
                raise Fail('script references unverified/later rule %s' % script[i])
            steps = steps + (apply_general_sym(sub, cfg) if sub.get('general') else apply_rule_sym(sub, cfg))
        else:
            steps = steps + macro_step_sym(M, cfg)
    if (cfg[0], cfg[1]) != (rule['q'], rule['d']): raise Fail('end state mismatch')
    for side, stack in ((0, cfg[2]), (1, cfg[3])):
        win = rule['win'][side]
        if len(stack) != len(win): raise Fail('end window size mismatch')
        for i, b in enumerate(win):
            sym, c = stack[-1 - i]
            if sym != b['sym']: raise Fail('end symbol mismatch')
            if 'fixed' in b:
                if isinstance(c, Lin) or c != b['fixed']: raise Fail('end fixed count mismatch')
            else:
                want = Lin(b['min'] + rule['diffs'].get(b['var'], 0), {b['var']: 1})
                if not cnt_lin(c).same(want): raise Fail('end count mismatch')
    # steps polynomial in rule vars y (count = y + min); this is what we use, not the claimed one
    rule['steps'] = steps
    return True

# ------------------------------------------------------------ main run

def initial_config(tm, k, off, nmin):
    tape = {}
    pos = 0; q = 0; steps = 0
    while True:
        t = tm[q][tape.get(pos, 0)]
        if t is None:
            return ('HALT', steps + 1)
        w, mv, q = t
        tape[pos] = w
        pos += mv
        steps += 1
        if steps >= nmin:
            rel = (pos - off) % k
            if (mv == 1 and rel == 0) or (mv == -1 and rel == k - 1):
                break
    first_right = pos if mv == 1 else pos + 1
    lo = min(tape); hi = max(tape)
    def blk(p): return ''.join(str(tape.get(p + i, 0)) for i in range(k))
    zero = '0' * k
    right = [[zero, INF]]
    rb = []
    p = first_right
    while p <= hi: rb.append(blk(p)); p += k
    while rb and rb[-1] == zero: rb.pop()
    for b in reversed(rb): push(right, b, 1)
    left = [[zero, INF]]
    lb = []
    p = first_right - k
    while p + k - 1 >= lo: lb.append(blk(p)); p -= k
    while lb and lb[-1] == zero: lb.pop()
    for b in reversed(lb): push(left, b, 1)
    return ('CFG', q, mv, left, right, steps)


def match_concrete(rule, left, right):
    env = {}
    for side, stack in ((0, left), (1, right)):
        win = rule['win'][side]
        if len(win) > len(stack): return None
        for i, b in enumerate(win):
            sym, c = stack[-1 - i]
            if sym != b['sym']: return None
            if 'fixed' in b:
                if c != b['fixed']: return None
            else:
                if c == INF or c < b['min']: return None
                env[b['var']] = c - b['min']
    return env


def general_selfloop(rule):
    """True if for every y >= 0 the end window of a verified general rule matches its own start window
    again (same symbols, equal fixed counts, var counts of the form mod*y' + min, y' affine with
    nonneg integer coefficients). Then once it matches, it applies forever."""
    for side in (0, 1):
        w, ew = rule['win'][side], rule['endwin'][side]
        if len(w) != len(ew): return False
        for b, e in zip(w, ew):
            if b['sym'] != e['sym']: return False
            if 'fixed' in b:
                if 'fixed' not in e or e['fixed'] != b['fixed']: return False
            else:
                ex = e['expr'] if 'expr' in e else Lin(e['fixed']) if e.get('fixed') != INF else None
                if ex is None: return False
                ex = ex + (-b['min'])
                m = b['mod']
                if ex.c < 0 or ex.c % m or any(a < 0 or a % m for a in ex.t.values()): return False
    return True


def match_general(rule, left, right):
    env = {}
    for side, stack in ((0, left), (1, right)):
        win = rule['win'][side]
        if len(win) > len(stack): return None
        for i, b in enumerate(win):
            sym, c = stack[-1 - i]
            if sym != b['sym']: return None
            if 'fixed' in b:
                if c != b['fixed']: return None
            else:
                if c == INF: return None
                n = c - b['min']
                if n < 0 or n % b['mod']: return None
                env[b['var']] = n // b['mod']
    return env


def run_main(cert, rules, M, max_loops):
    tm = M.tm
    k = cert['k']
    ic = initial_config(tm, k, cert['off'], cert['direct_steps_min'])
    if ic[0] == 'HALT':
        return ('HALT', ic[1], None, 0)
    _, q, d, left, right, steps = ic
    byqd = {}
    # order only affects speed, not soundness: like the prover, diff rules before general rules,
    # larger windows first, later (more refined) rules first among equals
    order = sorted(range(len(rules)), key=lambda i: (1 if rules[i].get('general') else 0,
                   -(len(rules[i]['win'][0]) + len(rules[i]['win'][1])), -i))
    for i in order:
        r = rules[i]
        byqd.setdefault((r['q'], r['d']), []).append(r)
    loops = 0
    apps = 0
    # If the certificate carries the prover's application log, follow it exactly (each logged
    # application must match, otherwise the certificate is rejected); else apply rules greedily.
    log = cert.get('log')
    byname = {r['name']: r for r in rules}
    logmap = None
    infq = {}
    for r in rules:
        if not r.get('general') and not any(dd < 0 for dd in r['diffs'].values()):
            infq.setdefault((r['q'], r['d']), []).append(r)
        if r.get('general') and general_selfloop(r):
            infq.setdefault((r['q'], r['d']), []).append(r)
    if log is not None:
        logmap = {}
        for li, nm in log:
            if nm not in byname:
                return ('REJECT: log uses unverified rule %s' % nm, steps, None, loops)
            logmap[int(li)] = byname[nm]
    while loops < max_loops:
        loops += 1
        applied = False
        if logmap is not None:
            # logged application, else only rules with no decreasing count (NONHALT witnesses)
            cand = [logmap[loops - 1]] if (loops - 1) in logmap else infq.get((q, d), [])
        else:
            cand = byqd.get((q, d), ())
        for r in cand:
            if (r['q'], r['d']) != (q, d):
                return ('REJECT: logged rule %s state mismatch at loop %d' % (r['name'], loops - 1), steps, None, loops)
            if r.get('general'):
                env = match_general(r, left, right)
                if env is None:
                    if logmap is not None and (loops - 1) in logmap:
                        return ('REJECT: logged rule %s does not match at loop %d' % (r['name'], loops - 1), steps, None, loops)
                    continue
                if general_selfloop(r):
                    return ('NONHALT', steps, r['name'], loops)
                if 'stepint' not in r:
                    D = 1
                    for cf in r['steps'].m.values(): D = D * cf.denominator // math.gcd(D, cf.denominator)
                    r['stepint'] = (D, [(int(cf * D), k) for k, cf in r['steps'].m.items()])
                D, terms = r['stepint']
                tot = 0
                for cf, k in terms:
                    t = cf
                    for x, e in k: t *= env[x] ** e
                    tot += t
                qq, rr = divmod(tot, D)
                assert rr == 0
                steps += qq
                for side, stack in ((0, left), (1, right)):
                    del stack[len(stack) - len(r['win'][side]):]
                    for b in reversed(r['endwin'][side]):
                        if 'fixed' in b: cnt = b['fixed']
                        else:
                            e = b['expr']
                            cnt = e.c + sum(a * env[v] for v, a in e.t.items())
                            assert cnt >= 0
                            if cnt == 0: continue
                        push(stack, b['sym'], cnt)
                applied = True
                apps += 1
                break
            env = match_concrete(r, left, right)
            if env is None:
                if logmap is not None and (loops - 1) in logmap:
                    return ('REJECT: logged rule %s does not match at loop %d' % (r['name'], loops - 1), steps, None, loops)
                continue
            dec = [(v, -dd) for v, dd in r['diffs'].items() if dd < 0]
            if not dec:
                return ('NONHALT', steps, r['name'], loops)
            n = min(env[v] // dd + 1 for v, dd in dec)
            # exact steps: sum_{j<n} S(env + j*diff); the sum polynomial in (vars, N) is computed once
            # per rule (Newton forward differences) and evaluated with exact integer arithmetic
            if 'sumint' not in r:
                J = '__j'; NN = '__n'
                s = {v: P({((v, 1),): Fraction(1)}) + P({((J, 1),): Fraction(r['diffs'].get(v, 0))}) for v in r['diffs']}
                SP = sum_over(r['steps'].sub(s), J, P({((NN, 1),): Fraction(1)}))
                D = 1
                for cf in SP.m.values(): D = D * cf.denominator // math.gcd(D, cf.denominator)
                r['sumint'] = (D, [(int(cf * D), k) for k, cf in SP.m.items()])
            D, terms = r['sumint']
            ev = dict(env); ev['__n'] = n
            tot = 0
            for cf, k in terms:
                t = cf
                for x, e in k: t *= ev[x] ** e
                tot += t
            qq, rr = divmod(tot, D)
            assert rr == 0
            steps += qq
            for side, stack in ((0, left), (1, right)):
                win = r['win'][side]
                del stack[len(stack) - len(win):]
                for b in reversed(win):
                    if 'fixed' in b: cnt = b['fixed']
                    else:
                        cnt = env[b['var']] + b['min'] + n * r['diffs'].get(b['var'], 0)
                        assert cnt >= 0
                        if cnt == 0: continue
                    push(stack, b['sym'], cnt)
            applied = True
            apps += 1
            break
        if applied: continue
        rd, wr = (right, left) if d == 1 else (left, right)
        sym, c = rd[-1]
        res = M.go(q, d, sym)
        if res[0] == 'HALT':
            steps += res[2]
            if c != INF:
                if c == 1: rd.pop()
                else: rd[-1][1] = c - 1
            push(rd, res[1], 1)
            ones = sum(b.count('1') * n for st_ in (left, right) for b, n in st_ if n != INF)
            return ('HALT', steps, ones, loops)
        if res[0] == 'LOOP':
            return ('NONHALT-INBLOCK', steps, None, loops)
        _, nb, nq, nd, s = res
        if nq == q and nd == d:
            if c == INF:
                return ('NONHALT-SWEEP', steps, None, loops)
            rd.pop(); push(wr, nb, c); steps += c * s
        else:
            if c != INF:
                if c == 1: rd.pop()
                else: rd[-1][1] = c - 1
            push(wr if nd == d else rd, nb, 1)
            q, d = nq, nd
            steps += s
    return ('UNDECIDED', steps, None, loops)


def load_rule(j):
    if j.get('type') == 'general':
        def lb(b):
            e = {'sym': b['sym']}
            if 'fixed' in b: e['fixed'] = INF if b['fixed'] == 'inf' else int(b['fixed'])
            else: e['var'] = b['var']; e['min'] = int(b['min']); e['mod'] = int(b['mod'])
            return e
        def le(b):
            e = {'sym': b['sym']}
            if 'fixed' in b: e['fixed'] = INF if b['fixed'] == 'inf' else int(b['fixed'])
            else:
                ex = dict(b['expr'])
                cc = int(ex.pop('const'))
                e['expr'] = Lin(cc, {v: int(a) for v, a in ex.items()})
            return e
        return {'name': j['name'], 'general': True, 'q': 'ABCDEFGH'.index(j['state']),
                'd': 1 if j['dir'] == 'R' else -1,
                'win': [[lb(b) for b in j['left']], [lb(b) for b in j['right']]],
                'endwin': [[le(b) for b in j['end_left']], [le(b) for b in j['end_right']]],
                'loops': int(j['loops']), 'script': [tuple(x) for x in j.get('script', [])]}
    win = []
    for side in ('left', 'right'):
        w = []
        for b in j[side]:
            e = {'sym': b['sym']}
            if 'fixed' in b: e['fixed'] = INF if b['fixed'] == 'inf' else int(b['fixed'])
            else: e['var'] = b['var']; e['min'] = int(b['min'])
            w.append(e)
        win.append(w)
    return {'name': j['name'], 'q': 'ABCDEFGH'.index(j['state']), 'd': 1 if j['dir'] == 'R' else -1,
            'win': win, 'diffs': {v: int(x) for v, x in j['diffs'].items()}, 'loops': int(j['loops']),
            'script': [tuple(x) for x in j.get('script', [])]}


def main():
    if sys.argv[1].endswith('.gz'):
        import gzip
        cert = json.load(gzip.open(sys.argv[1], 'rt'))
    else:
        cert = json.load(open(sys.argv[1]))
    max_loops = int(sys.argv[2]) if len(sys.argv) > 2 else 10**8
    if cert.get('claim') == 'RUNNING' and 'loops_total' in cert and len(sys.argv) <= 2:
        # lower-bound certificate: replay exactly the prover's loops; certifies no halt before that point
        max_loops = int(cert['loops_total'])
    tm = parse(cert['machine'])
    M = MacroTM(tm, cert['k'])
    verified = {}
    rules = []
    for j in cert['rules']:
        r = load_rule(j)
        try:
            verify_rule(M, r, verified)
        except Fail as e:
            print('rule %s FAILED verification: %s' % (r['name'], e))
            continue
        verified[r['name']] = r
        rules.append(r)
    print('verified %d/%d rules' % (len(rules), len(cert['rules'])))
    res = run_main(cert, rules, M, max_loops)
    status, steps, extra, loops = res
    def sci(n):
        s = str(n)
        return s if len(s) < 25 else '%s.%se%d' % (s[0], s[1:6], len(s) - 1)
    if status == 'HALT':
        print('RESULT HALT steps=%s ones=%s loops=%d' % (sci(steps), sci(extra) if extra is not None else '?', loops))
        if 'claimed_steps' in cert:
            print('claimed steps match:', str(steps) == cert['claimed_steps'])
    elif status == 'NONHALT':
        print('RESULT NONHALT (rule %s applies forever) after %s steps, loops=%d' % (extra, sci(steps), loops))
    elif status == 'UNDECIDED' and cert.get('claim') == 'RUNNING' and loops >= int(cert.get('loops_total', -1)) > 0:
        print('RESULT NO-HALT-BEFORE: the machine does not halt within the first %s steps '
              '(exact count %s digits; replayed %d loops)' % (sci(steps), len(str(steps)), loops))
    else:
        print('RESULT', status, 'steps=%s loops=%d' % (sci(steps), loops))


if __name__ == '__main__':
    main()
