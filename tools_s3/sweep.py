#!/usr/bin/env python3
"""s3-counters: parameter sweep of the macro shapes of a machine (exploration / triage tool).
For each abstract edge-event shape K seen on the real trajectory, instantiate its exponents on a grid,
run the exact simulator (fastsim) from that instance and record the outcome:
   'ret'  : reached (after >= 1 step) an edge event whose abstract shape is one of the known shapes
   'halt' : halted (with the halting step)
   'new'  : reached edge events only of unknown shapes within the op limit
   'lim'  : op limit.
usage: sweep.py <machine> [ops_traj] [grid] [maxops]"""
import sys, os, itertools, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fastsim import Sim, all_words, Halted, canon
from autoshape import abstract

def traj_keys(m, ops, thr=3):
    s = Sim(m, all_words(2)); keys = {}
    try:
        for i in range(ops):
            s.op()
            if i % 500 == 0: s.compress()
            if (s.d == -1 and not s.L) or (s.d == 1 and not s.R):
                k, ex = abstract(canon(s.L), canon(s.R), s.q, s.d, thr)
                keys.setdefault(k, []).append(ex)
    except Halted:
        pass
    return keys

def instance(key, exps):
    """build Sim side lists from an abstract key string and exponent values."""
    toks = key.split(); it = iter(exps)
    hi = next(i for i, t in enumerate(toks) if t.endswith('>') and len(t) == 2 or (t.startswith('<') and len(t) == 2))
    def items(ts):
        out = []
        for t in ts:
            if t == '0^inf': continue
            if t.endswith('^@'):
                w = t[:-2].strip('()'); out.append([tuple(int(c) for c in w), next(it)])
            else: out.append([tuple(int(c) for c in t), 1])
        return out
    L = items(toks[:hi]); h = toks[hi]; R = items(toks[hi + 1:])
    q, d = (ord(h[0]) - 65, 1) if h.endswith('>') else (ord(h[1]) - 65, -1)
    # Sim sides are outward lists with outward word order
    Lout = [[w[::-1], c] for w, c in L[::-1]]
    return Lout, R, q, d

def run_instance(m, key, exps, known, maxops, thr=3, deep=False):
    s = Sim(m, all_words(2)); L, R, q, d = instance(key, exps)
    s.L = [list(x) for x in L]; s.R = [list(x) for x in R]; s.q = q; s.d = d
    try:
        for i in range(maxops):
            s.op()
            if i % 500 == 0: s.compress()
            if (s.d == -1 and not s.L) or (s.d == 1 and not s.R):
                k, ex = abstract(canon(s.L), canon(s.R), s.q, s.d, thr)
                if k in known and not deep: return ('ret', k, tuple(ex), s.steps)
    except Halted as h:
        return ('halt', h.args[0][0])
    return ('ret',) if deep else ('lim',)

def sweep(m, ops=300000, grid=8, maxops=200000, thr=3, maxkeys=12, samples=40, seed=1, show=True, deep=False):
    keys = traj_keys(m, ops, thr)
    known = set(keys)
    rnd = random.Random(seed); summary = {}
    for k, vecs in sorted(keys.items(), key=lambda x: -len(x[1]))[:maxkeys]:
        n = len(vecs[0]); res = {'ret': 0, 'halt': [], 'lim': 0}
        cands = list(itertools.product(range(thr, thr + grid), repeat=n)) if n <= 2 else \
            [tuple(rnd.randint(thr, thr + grid) for _ in range(n)) for _ in range(samples)]
        if len(cands) > samples: cands = rnd.sample(cands, samples)
        for ex in cands:
            r = run_instance(m, k, ex, known, maxops, thr, deep)
            if r[0] == 'ret': res['ret'] += 1
            elif r[0] == 'halt': res['halt'].append(ex)
            else: res['lim'] += 1
        summary[k] = (len(vecs), res)
        if show:
            print('%5d %-70s ret=%d halt=%d lim=%d %s' % (len(vecs), k[:70], res['ret'], len(res['halt']), res['lim'],
                                                        ('halting: %s' % res['halt'][:6]) if res['halt'] else ''))
    return summary

if __name__ == '__main__':
    m = sys.argv[1]
    sweep(m, int(sys.argv[2]) if len(sys.argv) > 2 else 300000, int(sys.argv[3]) if len(sys.argv) > 3 else 8,
          int(sys.argv[4]) if len(sys.argv) > 4 else 200000)
