"""Print compressed tape snapshots at head-record times. usage: peek.py MACHINE STEPS [NSNAP]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tmlib import Sim

def compress(s, maxp=12, minrep=3):
    out = []; i = 0; n = len(s)
    while i < n:
        best = (1, 1, 0)  # (cover, p, r)
        for p in range(1, maxp + 1):
            if i + p > n: break
            blk = s[i:i+p]; r = 1
            while s[i + r*p: i + (r+1)*p] == blk: r += 1
            if r >= minrep or (r >= 2 and p >= 3):
                if r * p > best[0]: best = (r * p, p, r)
        cov, p, r = best
        if r > 1:
            out.append(f'({s[i:i+p]})^{r}' if p > 1 else f'{s[i]}^{r}'); i += p * r
        else:
            out.append(s[i]); i += 1
    # merge adjacent literal chars
    res = []; buf = ''
    for t in out:
        if len(t) == 1: buf += t
        else:
            if buf: res.append(buf); buf = ''
            res.append(t)
    if buf: res.append(buf)
    return ' '.join(res)

def snap(sim):
    L, q, b, R = sim.word()
    return f'{compress(L)}  <{"ABCDEFGH"[q]}{b}>  {compress(R)}'

if __name__ == '__main__':
    m = sys.argv[1]; steps = int(sys.argv[2]); nsnap = int(sys.argv[3]) if len(sys.argv) > 3 else 12
    s = Sim(m); recs = []
    lo, hi = 0, 0
    while s.steps < steps and not s.halted:
        s.step()
        if s.pos < lo or s.pos > hi:
            lo, hi = min(lo, s.pos), max(hi, s.pos)
            recs.append((s.steps, 'L' if s.pos == lo else 'R', snap(s) if s.steps > steps // 4 else None))
    recs = [r for r in recs if r[2]]
    for st, side, sn in recs[-nsnap:]:
        print(st, side, sn)
    if s.halted: print('HALTED at', s.steps + 1)
