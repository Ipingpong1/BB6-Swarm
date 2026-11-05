#!/usr/bin/env python3
"""s3-counters exploration tool: exact concrete simulator on run-length tapes with arbitrary-word blocks.
Each side is a list of [word(tuple, outward order), count] read outward from the head (index 0 = nearest).
Ops: chain across a whole block when the TM crosses one copy of the word in the same state; otherwise
single steps.  Literal runs are periodically re-compressed into blocks.  Exact step counts (python int)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def parse_tm(m):
    T = {}
    for s, p in enumerate(m.split('_')):
        for b in range(2):
            t = p[3 * b:3 * b + 3]
            T[(s, b)] = None if t[0] == '-' else (int(t[0]), 1 if t[1] == 'R' else -1, ord(t[2]) - 65)
    return T

class Halted(Exception): pass

class Sim:
    def __init__(self, m, vocab=None):
        self.T = parse_tm(m); self.L = []; self.R = []; self.q = 0; self.d = 1; self.steps = 0
        self.ccache = {}; self.vocab = vocab or []; self.ops = 0
    def side(self): return self.R if self.d == 1 else self.L
    def other(self): return self.L if self.d == 1 else self.R
    def cross(self, q, w, d):
        key = (q, w, d)
        if key in self.ccache: return self.ccache[key]
        cells = list(w); pos = 0; n = 0; seen = set()
        while 0 <= pos < len(cells):
            st = (q, pos, tuple(cells))
            if st in seen: self.ccache[key] = None; return None
            seen.add(st); tr = self.T[(q, cells[pos])]
            if tr is None: self.ccache[key] = None; return None
            wr, mv, nq = tr; cells[pos] = wr; pos += mv * d; q = nq; n += 1
        r = None
        if pos == len(cells) and q == key[0]:
            nw = tuple(cells[::-1]); L = len(nw); k = 1
            for p in range(1, L + 1):
                if L % p == 0 and nw[:p] * (L // p) == nw: k = L // p; nw = nw[:p]; break
            r = (nw, n, k)
        self.ccache[key] = r; return r
    @staticmethod
    def push(st, w, c):
        if st and st[0][0] == w: st[0][1] += c
        else: st.insert(0, [w, c])
    def op(self):
        S = self.side(); O = self.other()
        if S and len(S[0][0]) > 0 and S[0][1] >= 2:
            r = self.cross(self.q, S[0][0], self.d)
            if r is not None:
                w, c = S.pop(0); self.push(O, r[0], c * r[2]); self.steps += r[1] * c; self.ops += 1; return
        # single step: take first bit
        if not S: b = 0
        else:
            w, c = S[0]
            b = w[0]
            if c == 1: S.pop(0)
            else: S[0][1] -= 1
            if len(w) > 1: S.insert(0, [w[1:], 1])
        tr = self.T[(self.q, b)]
        if tr is None:
            if S is not None and (S or b == 0):
                pass
            raise Halted((self.steps, 'ABCDEF'[self.q], b))
        wr, mv, nq = tr
        if mv == self.d: self.push(O, (wr,), 1)
        else: self.push(S, (wr,), 1)
        self.d = mv; self.q = nq; self.steps += 1; self.ops += 1
    def compress(self):
        for st in (self.L, self.R):
            bits = [];
            out = expand_compress(st, self.vocab)
            st[:] = out
    def run(self, maxops, every=200):
        for i in range(maxops):
            self.op()
            if i % every == every - 1: self.compress()
    def tape(self):
        def fmt(st, rev):
            toks = []
            for w, c in st:
                ws = ''.join(map(str, w[::-1] if rev else w))
                toks.append(ws if c == 1 else (('(%s)' % ws if len(ws) > 1 else ws) + '^%d' % c))
            return toks[::-1] if rev else toks
        h = ('%s>' % 'ABCDEF'[self.q]) if self.d == 1 else ('<%s' % 'ABCDEF'[self.q])
        return ' '.join(fmt(self.L, True) + [h] + fmt(self.R, False))

def expand_compress(st, vocab, maxlit=64):
    """re-compress: split items into literal bits where the block count is small, then greedily
    re-form blocks of vocabulary words (outward order) with count >= 2.  Exact (string preserved)."""
    out = []; lit = []
    def flush():
        i = 0; n = len(lit)
        while i < n:
            best = None
            for w in vocab:
                L = len(w)
                if tuple(lit[i:i + L]) != w: continue
                k = 1
                while tuple(lit[i + k * L:i + (k + 1) * L]) == w: k += 1
                if k >= 2 and (best is None or k * L > best[1] * len(best[0])): best = (w, k)
            if best:
                Sim.push_back(out, best[0], best[1]); i += best[1] * len(best[0])
            else:
                Sim.push_back(out, (lit[i],), 1); i += 1
        lit.clear()
    for w, c in st:
        if c * len(w) <= 12 or (c * len(w) <= maxlit and (c == 1 or w not in vocab)):
            lit.extend(list(w) * c)
        else:
            flush(); Sim.push_back(out, w, c)
    flush()
    return out

def _push_back(st, w, c):
    if st and st[-1][0] == w: st[-1][1] += c
    else: st.append([w, c])
Sim.push_back = staticmethod(_push_back)

def all_words(maxlen=4):
    """primitive words up to maxlen in both orientations"""
    import itertools
    ws = []
    for L in range(1, maxlen + 1):
        for t in itertools.product((0, 1), repeat=L):
            prim = all(t != t[:p] * (L // p) for p in range(1, L) if L % p == 0)
            if prim: ws.append(t)
    return ws

if __name__ == '__main__':
    m = sys.argv[1]; maxops = int(sys.argv[2])
    s = Sim(m, all_words(int(sys.argv[3]) if len(sys.argv) > 3 else 3))
    try: s.run(maxops)
    except Halted as h: print('HALT', h)
    s.compress(); print(s.steps, s.ops); print(s.tape()[:2000])

def canon(st, inf=True, small=6):
    """canonical-ish concrete form of a side (outward list of [word,count]); string preserved."""
    items = []
    for w, c in st:
        L = len(w)
        for p in range(1, L + 1):
            if L % p == 0 and w[:p] * (L // p) == w: c = c * (L // p); w = w[:p]; break
        if c * len(w) <= small or c < 3:
            for _ in range(c):
                for x in w: items.append(('b', x))
        else: items.append(('r', w, c))
    changed = True
    while changed:
        changed = False
        res = []
        for it in items:
            if it[0] == 'r' and res and res[-1][0] == 'r' and res[-1][1] == it[1]:
                res[-1] = ('r', it[1], res[-1][2] + it[2]); changed = True
            else: res.append(it)
        items = res
        for i in range(len(items) - 1):
            if items[i][0] == 'b' and items[i + 1][0] == 'r' and items[i + 1][1][-1] == items[i][1]:
                w = items[i + 1][1]; items[i:i + 2] = [('r', (w[-1],) + w[:-1], items[i + 1][2]), items[i]]; changed = True; break
        if changed: continue
        for i in range(len(items)):
            if items[i][0] == 'r':
                w = items[i][1]; L = len(w)
                if len(items) >= i + 1 + L and all(items[i + 1 + j] == ('b', w[j]) for j in range(L)):
                    items[i:i + 1 + L] = [('r', w, items[i][2] + 1)]; changed = True; break
        if changed: continue
        if inf:
            while items and (items[-1] == ('b', 0) or (items[-1][0] == 'r' and set(items[-1][1]) == {0})):
                items.pop(); changed = True
    # re-form literal runs into blocks (outward greedy, words up to 4, count >= 3)
    out = []; lit = []
    def flush():
        i = 0
        while i < len(lit):
            best = None
            for L in range(1, 5):
                w = tuple(lit[i:i + L])
                if len(w) < L: break
                k = 1
                while tuple(lit[i + k * L:i + (k + 1) * L]) == w: k += 1
                if k >= 3 and (best is None or k * L > best[1] * len(best[0])): best = (w, k)
            if best: out.append(('r',) + best); i += best[1] * len(best[0])
            else: out.append(('b', lit[i])); i += 1
        lit.clear()
    for it in items:
        if it[0] == 'b': lit.append(it[1])
        else: flush(); out.append(it)
    flush()
    return out

def ctape(sim):
    def fmt(items, rev):
        toks = []
        for it in items:
            if it[0] == 'b': toks.append(str(it[1]))
            else:
                ws = ''.join(map(str, it[1][::-1] if rev else it[1]))
                toks.append(('(%s)' % ws if len(ws) > 1 else ws) + '^%d' % it[2])
        return toks[::-1] if rev else toks
    h = ('%s>' % 'ABCDEF'[sim.q]) if sim.d == 1 else ('<%s' % 'ABCDEF'[sim.q])
    return ' '.join(fmt(canon(sim.L), True) + [h] + fmt(canon(sim.R), False))
