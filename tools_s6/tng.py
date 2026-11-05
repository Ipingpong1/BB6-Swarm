"""S7 learner: Token-N-Gram (TNG) pattern languages over run-length tokens with capped exponents.

A configuration word u h v (u,v in {0,1}*) is abstracted as:
  left : 0^inf then maximal runs of u (leading zeros stripped) -> tokens (sym, min(len,K))
  right: maximal runs of v (trailing zeros stripped)            -> tokens, then 0^inf
The learned language L(K,n) = all words whose left token n-grams, right token n-grams and head
context (last n-1 left tokens, h, first n-1 right tokens) were all observed.  It is regular; we build
its DFA, check closure (automata.closure_check) and on failure add the successor word of the
counterexample to the data (CEGAR), until closed / a halting word enters L / budget exhausted.
Certificates are DFAs verified by the independent check_dfa.py.
"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tmlib import parse, Sim
from automata import minimize, closure_check

LB, RB = 'L', 'R'

def runs(bits):
    out = []
    for x in bits:
        if out and out[-1][0] == x: out[-1][1] += 1
        else: out.append([x, 1])
    return out

def split_word(w):
    for i, a in enumerate(w):
        if a >= 2:
            return w[:i], a, w[i + 1:]
    raise ValueError('no head')

class TNG:
    def __init__(self, n_states, K, n, M=1):
        self.ns = n_states; self.K = K; self.n = n; self.M = M
        self.SL = set(); self.SR = set(); self.SH = set()
        self.LH = set(); self.HP = set()   # (lctx,h) pairs and head-context prefixes

    def tok(self, u, left):
        u = list(u)
        if left:
            i = 0
            while i < len(u) and u[i] == 0: i += 1
            u = u[i:]
        else:
            j = len(u)
            while j > 0 and u[j - 1] == 0: j -= 1
            u = u[:j]
        return tuple((x, self.cls(c)) for x, c in runs(u))

    def cls(self, c):
        K, M = self.K, self.M
        return c if c < K else K + (c - K) % M

    def nxt(self, cl):
        K, M = self.K, self.M
        if cl < K - 1: return cl + 1
        if cl == K - 1: return K
        return K + (cl - K + 1) % M

    def add_word(self, w):
        u, h, v = split_word(w)
        n = self.n
        tl = self.tok(u, True); tr = self.tok(v, False)
        P = (LB,) * (n - 1) + tl
        new = False
        for i in range(len(tl)):
            win = P[i:i + n]
            if win not in self.SL: self.SL.add(win); new = True
        lctx = P[len(P) - (n - 1):] if n > 1 else ()
        Q = tr + (RB,) * (n - 1)
        for i in range(len(tr)):
            win = Q[i:i + n]
            if win not in self.SR: self.SR.add(win); new = True
        rctx = Q[:n - 1]
        key = (lctx, h, rctx)
        if key not in self.SH:
            self.SH.add(key); new = True
            self.LH.add((lctx, h))
            for k in range(n):
                self.HP.add((lctx, h, rctx[:k]))
        return new

    # ---- DFA construction ----
    def _complete_right(self, st, t):
        # st = (lctx, h, first, rlast, cnt) ; returns updated or None (dead)
        lctx, h, first, rlast, cnt = st
        n = self.n
        if lctx is not None:
            f2 = first + (t,)
            if len(f2) == n - 1:
                if (lctx, h, f2) not in self.SH: return None
                lctx = h = first = None
            else:
                if (lctx, h, f2) not in self.HP: return None
                first = f2
        if cnt >= n - 1:
            if rlast + (t,) not in self.SR: return None
        if n > 1:
            rlast = (rlast + (t,))[-(n - 1):]
        cnt = min(cnt + 1, n - 1)
        return (lctx, h, first, rlast, cnt)

    def trans(self, s, a):
        K, n = self.K, self.n
        if s[0] == 'L':
            _, ctx, run = s
            if a >= 2:
                if run is not None:
                    win = ctx + (run,)
                    if win not in self.SL: return None
                    ctx = win[1:] if n > 1 else ()
                if (ctx, a) not in self.LH: return None
                if n == 1:
                    if ((), a, ()) not in self.SH: return None
                    return ('R', None, None, None, (), 0, None)
                return ('R', ctx, a, (), (), 0, None)
            if run is None:
                return s if a == 0 else ('L', ctx, (1, 1))
            if run[0] == a:
                return ('L', ctx, (a, self.nxt(run[1])))
            win = ctx + (run,)
            if win not in self.SL: return None
            return ('L', win[1:] if n > 1 else (), (a, 1))
        else:
            _, lctx, h, first, rlast, cnt, run = s
            if a >= 2: return None
            if run is None:
                return ('R', lctx, h, first, rlast, cnt, (a, 1))
            if run[0] == a:
                return ('R', lctx, h, first, rlast, cnt, (a, self.nxt(run[1])))
            r = self._complete_right((lctx, h, first, rlast, cnt), run)
            if r is None: return None
            return ('R',) + r + ((a, 1),)

    def accepting(self, s):
        if s[0] != 'R': return False
        _, lctx, h, first, rlast, cnt, run = s
        st = (lctx, h, first, rlast, cnt)
        if run is not None and run[0] == 1:
            st = self._complete_right(st, run)
            if st is None: return False
        lctx, h, first, rlast, cnt = st
        n = self.n
        if lctx is not None:
            fp = first + (RB,) * (n - 1 - len(first))
            if (lctx, h, fp) not in self.SH: return False
        if n > 1:
            tail = rlast + (RB,) * (n - 1)
            for k in range(len(rlast)):
                if tail[k:k + n] not in self.SR: return False
        return True

    def build(self, max_states=200000):
        nsym = 2 + 2 * self.ns
        init = ('L', (LB,) * (self.n - 1), None)
        ids = {init: 0}; states = [init]; delta = []
        DEAD = None
        i = 0
        while i < len(states):
            s = states[i]; row = []
            for a in range(nsym):
                t = self.trans(s, a) if s is not DEAD else None
                if t is None:
                    if DEAD is None:
                        DEAD = ('DEAD',); ids[DEAD] = len(states); states.append(DEAD)
                    row.append(ids[DEAD])
                    continue
                if t not in ids:
                    ids[t] = len(states); states.append(t)
                    if len(states) > max_states: return None
                row.append(ids[t])
            delta.append(row)
            i += 1
            if s == ('DEAD',):
                delta[-1] = [ids[s]] * nsym
        acc = {ids[s] for s in states if s != ('DEAD',) and self.accepting(s)}
        return minimize(len(states), 0, acc, delta, nsym)

def collect_words(m, steps, dense=3000, samples=3000):
    """Words (symbol index lists) from simulation: every step for `dense` steps, then sampled."""
    s = Sim(m); words = []
    every = max(1, (steps - dense) // samples)
    def cur():
        L, q, b, R = s.word()
        return [int(c) for c in L] + [2 + 2 * q + b] + [int(c) for c in R]
    words.append(cur())
    while s.steps < steps and not s.halted:
        s.step()
        if s.halted: break
        if s.steps < dense or s.steps % every == 0:
            words.append(cur())
    return words, s.halted

def decide(m, K, n, sim_steps=20000, max_iter=400, max_states=100000, words=None, verbose=False, M=1):
    ns, T = parse(m)
    if words is None:
        words, halted = collect_words(m, sim_steps)
        if halted:
            return {'result': 'HALTS_IN_SIM'}
    g = TNG(ns, K, n, M)
    for w in words: g.add_word(w)
    for it in range(max_iter):
        dfa = g.build(max_states)
        if dfa is None:
            return {'result': 'FAIL', 'reason': 'dfa too big', 'iter': it}
        N, s0, F, d = dfa
        r = closure_check(ns, T, N, s0, F, d, maxcex=64)
        if isinstance(r, list):
            new = False
            for _, w1, w2 in r:
                new |= g.add_word(w2)
            if not new:
                return {'result': 'FAIL', 'reason': 'internal: counterexample added nothing', 'iter': it}
            continue
        if r is None:
            return {'result': 'NONHALT', 'iter': it, 'dfa': {'nstates': N, 'start': s0, 'accept': sorted(F), 'delta': d},
                    'sizes': (len(g.SL), len(g.SR), len(g.SH))}
        if r[0] == 'C1':
            return {'result': 'FAIL', 'reason': 'halting word in learned language', 'iter': it, 'word': r[1]}
        if r[0] == 'C0':
            g.add_word([2]); continue
        new = g.add_word(r[2])
        if not new:
            return {'result': 'FAIL', 'reason': 'internal: counterexample added nothing', 'iter': it}
        if verbose: print(it, N, len(g.SL), len(g.SR), len(g.SH))
    return {'result': 'FAIL', 'reason': 'iteration budget', 'iter': max_iter}

if __name__ == '__main__':
    m = sys.argv[1]; K = int(sys.argv[2]); n = int(sys.argv[3])
    t0 = time.time()
    r = decide(m, K, n, verbose=True)
    r.pop('dfa', None)
    print(r, f'{time.time()-t0:.1f}s')
