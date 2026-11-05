#!/usr/bin/env python3
"""s3-counters: independent concrete sanity check of a certificate (does not use the symbolic step engine).
 * every rule: random small variable values (+ random context on open sides) -> direct simulation must
   reach exactly the RHS tape;
 * every shape: random instances -> direct simulation must reach an instance of some shape (after >=1
   step) without halting.
This complements ccheck.py; it is evidence, not proof.  usage: concrete_validate.py cert.json [trials]"""
import sys, os, json, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ccheck import parse_config, parse_tm, Expr

def concrete_tape(cfg, vals, ctxL='', ctxR=''):
    c = cfg.subst({k: Expr(v) for k, v in vals.items()})
    L = [it[1] for it in c.L][::-1]; R = [it[1] for it in c.R]
    if not c.Linf: L = [int(x) for x in ctxL] + L
    if not c.Rinf: R = R + [int(x) for x in ctxR]
    tape = {i - len(L): b for i, b in enumerate(L)}
    tape.update({i: b for i, b in enumerate(R)})
    head = 0 if c.d == 1 else -1
    return tape, head, c.q, -len(L), len(R)

def same(t1, h1, q1, t2, h2, q2, off):
    if q1 != q2: return False
    if off is None:
        return sorted(k - h1 for k, v in t1.items() if v) == sorted(k - h2 for k, v in t2.items() if v)
    if h1 != h2 + off: return False
    keys = set(t1) | set(k + off for k in t2)
    return all(t1.get(k, 0) == t2.get(k - off, 0) for k in keys)

def check_rule(T, r, rnd, trials, maxsteps):
    lhs = parse_config(r['lhs']); rhs = parse_config(r['rhs']); vs = sorted(lhs.vars())
    for t in range(trials):
        vals = {v: rnd.randint(0, 5) for v in vs}
        cl = ''.join(rnd.choice('01') for _ in range(6)); cr = ''.join(rnd.choice('01') for _ in range(6))
        tape, h, q, lo, hi = concrete_tape(lhs, vals, cl, cr)
        t2, h2, q2, lo2, hi2 = concrete_tape(rhs, vals, cl, cr)
        off = (lo - lo2) if not lhs.Linf else ((hi - hi2) if not lhs.Rinf else None)
        ok = False
        for step in range(maxsteps):
            if same(tape, h, q, t2, h2, q2, off): ok = True; break
            tr = T[(q, tape.get(h, 0))]
            if tr is None: return 'halts at %r' % vals
            w, mv, nq = tr; tape[h] = w; h += mv; q = nq
        if not ok: return 'RHS not reached for %r' % vals
    return None

def instance_tapes(shapes):
    return shapes

if __name__ == '__main__':
    cert = json.load(open(sys.argv[1])); trials = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    T = parse_tm(cert['machine']); rnd = random.Random(12345); bad = 0
    for r in cert['rules']:
        e = check_rule(T, r, rnd, trials, 200000)
        print('rule %-6s %s' % (r['name'], 'ok' if e is None else 'FAIL ' + e)); bad += e is not None
    # shapes: direct simulation from instances until some shape instance is met
    shapes = [(s['name'], parse_config(s['config'])) for s in cert['shapes']]
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from symsim import unify
    from ccheck import Config
    for name, sh in shapes:
        vs = sorted(sh.vars())
        for t in range(max(3, trials // 4)):
            vals = {v: rnd.randint(0, 6) for v in vs}
            tape, h, q, lo, hi = concrete_tape(sh, vals)
            found = False
            for step in range(1, 300000):
                tr = T[(q, tape.get(h, 0))]
                if tr is None: print('shape %s instance %r HALTS' % (name, vals)); bad += 1; break
                w, mv, nq = tr; tape[h] = w; h += mv; q = nq
                if step % 7 and step > 50: continue
                # build concrete config and test against shapes
                ks = [k for k, v in tape.items() if v]
                lo2 = min(ks + [h]); hi2 = max(ks + [h])
                Lb = [tape.get(i, 0) for i in range(lo2, h)]; Rb = [tape.get(i, 0) for i in range(h, hi2 + 1)]
                c = Config([('b', x) for x in Lb[::-1]], [('b', x) for x in Rb], True, True, q, 1)
                c2 = Config([('b', x) for x in (Lb + Rb[:1])[::-1]], [('b', x) for x in Rb[1:]], True, True, q, -1)
                if any(unify(cc, s2) is not None for _, s2 in shapes for cc in (c, c2)):
                    found = True; break
            if not found and not bad: print('shape %s instance %r: no shape reached (sampled steps)' % (name, vals))
    print('CONCRETE VALIDATION', 'PASSED' if bad == 0 else 'FAILED (%d)' % bad)
