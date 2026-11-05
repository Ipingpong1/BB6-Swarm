"""Deep accelerated simulation: k-block macro machine on a run-length tape with chain steps
(q facing B^n with macro(q,B)=(B',same dir,q)  =>  B'^n behind, n*steps base steps).
Reports HALT with exact base step count, or the state after MAX macro steps.
usage: deep_sim.py MACHINE K MAX_MACRO"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tmlib import parse
from asc import Macro, HALT, LOOP

def deep(m, k, max_macro, report_every=0):
    ns, T = parse(m); M = Macro(T, k); Z = (0,) * k
    L, R = [], []; q = 0; d = 'R'; base = 0
    for it in range(max_macro):
        F = R if d == 'R' else L
        B = F[-1][0] if F else Z
        r = M.step(q, B, d)
        if r[0] == HALT:
            # count base steps inside the block up to (and including) the halting transition
            tape = list(B); pos = 0 if d == 'R' else k - 1; qq = q; s = 0
            while True:
                tr = T[qq][tape[pos]]
                s += 1
                if tr is None: break
                tape[pos] = tr[0]; pos += tr[1]; qq = tr[2]
            return 'HALT', it, base + s, (L, R)
        if r[0] == LOOP: return 'LOOP', it, base, None
        B2, d2, q2, st = r
        if d2 == d and q2 == q:
            if not F: return 'RUNAWAY', it, base, None
            blk, n = F.pop(); base += n * st
            O = L if d == 'R' else R
            if O and O[-1][0] == B2: O[-1][1] += n
            elif O or B2 != Z: O.append([B2, n])
            continue
        base += st
        if F:
            F[-1][1] -= 1
            if F[-1][1] == 0: F.pop()
        O = L if d2 == 'R' else R
        if O and O[-1][0] == B2: O[-1][1] += 1
        elif O or B2 != Z: O.append([B2, 1])
        q, d = q2, d2
    return 'RUNNING', max_macro, base, (len(L), len(R))

def best_k(m, ks=(1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 16, 20, 24, 32), probe=200000):
    best = None
    for k in ks:
        res, it, base, info = deep(m, k, probe)
        if res == 'HALT': return k, float('inf')
        ratio = base / max(it, 1)
        if best is None or ratio > best[1]: best = (k, ratio)
    return best

if __name__ == '__main__':
    m, k, mx = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    if k == 0:
        k, ratio = best_k(m)
        print('auto k =', k, 'ratio', round(ratio, 1))
    t0 = time.time()
    res, it, base, info = deep(m, k, mx)
    print(res, 'macro_steps', it, 'base_steps', base, 'runs', info if res != 'HALT' else '', f'{time.time()-t0:.1f}s')
