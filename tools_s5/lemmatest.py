"""lemmatest.py: concrete testing of symcheck lemmas (independent of symcheck's symbolic engine).

For random admissible variable values, the lemma LHS window is instantiated as a concrete tape;
open window sides ('...') get random context; the machine is run directly and we check that the
RHS configuration (same context) is reached before the head leaves the window.  Any mismatch is a
bug either in the lemma or in symcheck.
usage: python3 lemmatest.py <cert.json> [trials] [maxval]"""
import sys, json, random, re

def parse_machine(m):
    T = {}
    for s, row in enumerate(m.split('_')):
        for r in range(2):
            tr = row[3*r:3*r+3]
            T[(s, r)] = None if tr[2] in '-ZH' else (int(tr[0]), 1 if tr[1] == 'R' else -1, ord(tr[2]) - 65)
    return T

def ev(expr, val):
    expr = expr.replace(' ', '')
    tot = 0
    for sign, term in re.findall(r'([+-]?)([^+-]+)', expr):
        sg = -1 if sign == '-' else 1
        m = re.match(r'^(\d*)\*?([A-Za-z_]\w*)?$', term)
        coef = int(m.group(1)) if m.group(1) else 1
        if m.group(2): tot += sg * coef * val[m.group(2)]
        else: tot += sg * coef
    return tot

def inst(cfg, val):
    toks = cfg.split()
    h = [i for i, t in enumerate(toks) if re.match(r'^([A-H]>|<[A-H])$', t)][0]
    def side(ts):
        out = ''
        for t in ts:
            m = re.match(r'^\(([01]+)\)\^\{?([^}]*)\}?$', t)
            if m:
                n = ev(m.group(2), val)
                if n < 0: raise ValueError('negative exponent')
                out += m.group(1) * n
            else: out += t
        return out
    L = side(toks[1:h]); R = side(toks[h+1:-1])
    ht = toks[h]
    st = ord(ht[0]) - 65 if ht[1] == '>' else ord(ht[1]) - 65
    return toks[0], L, st, ht[1] == '>', R, toks[-1]

def run_test(T, lem, val, rng, maxsteps=10**6):
    e0, L, st, right, R, e1 = inst(lem['lhs'], val)
    f0, L2, st2, right2, R2, f1 = inst(lem['rhs'], val)
    pad = 30
    ctxL = ''.join(rng.choice('01') for _ in range(pad)) if e0 == '...' else '0' * pad
    ctxR = ''.join(rng.choice('01') for _ in range(pad)) if e1 == '...' else '0' * pad
    tape = [int(c) for c in ctxL + L + R + ctxR]
    lo, hi = len(ctxL), len(ctxL) + len(L) + len(R) - 1   # window
    pos = len(ctxL) + len(L) if right else len(ctxL) + len(L) - 1
    target = [int(c) for c in ctxL + L2 + R2 + ctxR]
    tpos = len(ctxL) + len(L2) if right2 else len(ctxL) + len(L2) - 1
    closed = (e0 == '$' and e1 == '$')
    def norm(tp, p):
        nz = [i for i, v in enumerate(tp) if v]
        if not nz: return ((), 0)
        a, b = min(nz), max(nz)
        return (tuple(tp[a:b+1]), p - a)
    tnorm = norm(target, tpos)
    for step in range(maxsteps + 1):
        if st == st2 and ((pos == tpos and tape == target) or (closed and norm(tape, pos) == tnorm)):
            return 'ok', step
        if e0 == '...' and pos < lo: return 'left window (left)', step
        if e1 == '...' and pos > hi: return 'left window (right)', step
        if pos < 0 or pos >= len(tape):
            if (pos < 0 and e0 == '...') or (pos >= len(tape) and e1 == '...'): return 'left window', step
            ext = [0] * 50
            if pos < 0: tape = ext + tape; pos += 50; tpos += 50; target = ext + target; lo += 50; hi += 50
            else: tape = tape + ext; target = target + ext
        tr = T[(st, tape[pos])]
        if tr is None: return 'HALT', step
        b, d, ns = tr; tape[pos] = b; pos += d; st = ns
    return 'timeout', maxsteps

def main():
    cert = json.load(open(sys.argv[1]))
    trials = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    maxval = int(sys.argv[3]) if len(sys.argv) > 3 else 8
    T = parse_machine(cert['machine'])
    rng = random.Random(1)
    bad = 0
    for name, lem in cert.get('lemmas', {}).items():
        res = {}
        for _ in range(trials):
            val = {v: int(lb) + rng.randrange(maxval) for v, lb in lem.get('vars', {}).items()}
            try:
                r, steps = run_test(T, lem, val, rng)
            except ValueError:
                continue
            res.setdefault(r, []).append(val)
        ok = res.get('ok', [])
        print('lemma %s: %d ok, other outcomes: %s' % (name, len(ok), {k: (len(v), v[0]) for k, v in res.items() if k != 'ok'}))
        bad += sum(len(v) for k, v in res.items() if k != 'ok')
    print('TOTAL non-ok:', bad)

main()
