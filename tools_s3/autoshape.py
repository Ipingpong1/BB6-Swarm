#!/usr/bin/env python3
"""s3-counters: guess invariant shapes from empirical edge events, then try autoprove + ccheck.
usage: autoshape.py <machine> [ops] [nshapes] [outdir]"""
import sys, os, json, re, time, signal
sys.setrecursionlimit(20000)
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fastsim import Sim, all_words, Halted, canon
import ccheck
from autoprove import prove_shapes

def edge_configs(m, ops, skip_frac=0.3, maxcfg=3000):
    s = Sim(m, all_words(2)); out = []
    try:
        for i in range(ops):
            s.op()
            if i % 500 == 0: s.compress()
            if (s.d == -1 and not s.L) or (s.d == 1 and not s.R):
                if i >= ops * skip_frac:
                    out.append((canon(s.L), canon(s.R), s.q, s.d))
                    if len(out) >= maxcfg: break
    except Halted as h:
        return None, 'HALT %s' % (h,)
    return out, s.steps

def shape_str(L, R, q, d, thr=3):
    names = iter('abcdefghijklmnopqrstuvwxyz')
    def side(items, rev):
        toks = []
        for it in items:
            if it[0] == 'b': toks.append(str(it[1]))
            else:
                w = it[1][::-1] if rev else it[1]; ws = ''.join(map(str, w))
                if it[2] >= thr: toks.append(('(%s)' % ws if len(ws) > 1 else ws) + '^' + next(names))
                else: toks.extend([ws] * it[2]) if len(ws) == 1 else toks.extend([ws] * it[2])
        return toks[::-1] if rev else toks
    lt = side(L, True); h = ('%s>' % 'ABCDEF'[q]) if d == 1 else ('<%s' % 'ABCDEF'[q]); rt = side(R, False)
    return ' '.join(['0^inf'] + lt + [h] + rt + ['0^inf'])

def abstract(L, R, q, d, thr=3):
    """returns (shape key with placeholders, exponent list)"""
    exps = []
    def side(items, rev):
        toks = []
        for it in items:
            if it[0] == 'b': toks.append(str(it[1]))
            else:
                w = it[1][::-1] if rev else it[1]; ws = ''.join(map(str, w))
                if it[2] >= thr: toks.append(('(%s)' % ws if len(ws) > 1 else ws) + '^@'); exps.append(it[2])
                else: toks.extend([ws] * it[2])
        return toks[::-1] if rev else toks
    lt = side(L, True); rt = side(R, False)
    # exps were collected L outward (head->left) then R; reorder to left-to-right token order
    nl = sum(1 for t in lt if t.endswith('^@'))
    exps = exps[:nl][::-1] + exps[nl:]
    h = ('%s>' % 'ABCDEF'[q]) if d == 1 else ('<%s' % 'ABCDEF'[q])
    return ' '.join(['0^inf'] + lt + [h] + rt + ['0^inf']), exps

def fill(key, exprs):
    it = iter(exprs); out = []
    for t in key.split():
        out.append(t.replace('@', next(it)) if t.endswith('^@') else t)
    return ' '.join(out)

def generalize(key, vecs):
    """variables with lower bounds; exact pairwise affine relations e_j = k*e_i + c (k in 1..4)."""
    n = len(vecs[0]); names = list('abcdefghijklmnopqrstuvwxyz') + ['v%d' % i for i in range(200)]
    expr = [None] * n; free = []
    for j in range(n):
        for i in free:
            xs = [v[i] for v in vecs]; ys = [v[j] for v in vecs]
            if len(set(xs)) < 2: continue
            found = None
            for k in (1, 2, 3, 4):
                c = ys[0] - k * xs[0]
                if all(y == k * x + c for x, y in zip(xs, ys)) and c + k * min(xs) >= 0:
                    found = (k, c); break
            if found:
                k, c = found; v, m, q = expr[i]
                const = k * m + c
                if const < 0: continue
                expr[j] = ('%s%s' % ('' if k * q == 1 else str(k * q), v), const, k, i); break
        if expr[j] is None:
            v = names[len(free)]; vals = [vv[j] for vv in vecs]; m = min(vals); q = 1
            if len(vals) >= 8:
                for qq in (6, 4, 3, 2):
                    if all((x - m) % qq == 0 for x in vals): q = qq; break
            if m > LBCAP: m = m - ((m - LBCAP) // q) * q   # cap the lower bound, keep the residue
            expr[j] = (v, m, q); free.append(j)
    strs = []
    for e in expr:
        if len(e) == 3:
            v, m, q = e; vs = v if q == 1 else '%d%s' % (q, v)
            strs.append('%s+%d' % (vs, m) if m else vs)
        else: strs.append('%s+%d' % (e[0], e[1]) if e[1] else e[0])
    return fill(key, strs)

def guess_shapes(m, ops=300000, thr=3):
    cfgs, info = edge_configs(m, ops)
    if cfgs is None: return None, info
    groups = {}
    for c in cfgs:
        key, ex = abstract(*c, thr=thr)
        groups.setdefault(key, []).append(ex)
    cnt = Counter()
    for key, vecs in groups.items():
        sh = generalize(key, vecs) if vecs[0] else key
        cnt[sh] += len(vecs)
    return cnt, info

LBCAP = 6
class Timeout(Exception): pass
def _alarm(sig, frm): raise Timeout()

def attempt(m, ops=300000, nshapes=8, tlimit=120, thr=3):
    cnt, info = guess_shapes(m, ops, thr)
    if cnt is None: return None, info, None
    shapes = [s for s, k in cnt.most_common(nshapes)]
    signal.signal(signal.SIGALRM, _alarm); signal.alarm(tlimit)
    try:
        cert, msg, P = prove_shapes(m, shapes)
    except Timeout:
        return None, 'timeout', shapes
    except RecursionError:
        return None, 'recursion', shapes
    finally:
        signal.alarm(0)
    return cert, msg, shapes

if __name__ == '__main__':
    m = sys.argv[1]; ops = int(sys.argv[2]) if len(sys.argv) > 2 else 300000
    ns = int(sys.argv[3]) if len(sys.argv) > 3 else 8
    cnt, info = guess_shapes(m, ops)
    print('shapes (%d distinct):' % len(cnt) if cnt else info)
    if cnt:
        for s, k in cnt.most_common(15): print('%5d  %s' % (k, s))
    cert, msg, shapes = attempt(m, ops, ns)
    print('RESULT:', msg[:1500])
    if cert:
        try:
            ccheck.check_certificate(json.loads(json.dumps(cert)))
            print('CCHECK VALID')
        except ccheck.CheckError as e:
            print('CCHECK INVALID', e)
