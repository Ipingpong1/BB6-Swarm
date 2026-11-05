"""Randomized differential test of ccheck's symbolic step engine against direct simulation.
Random machine + random symbolic configuration; apply ops (single_step / chain / regroup) symbolically while
recording the exact number of TM steps as an affine expression; then instantiate the variables with random
values and compare with direct simulation of the instantiated start tape."""
import sys, os, random
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import ccheck as K
from ccheck import Expr, Config, Checker, CheckError, parse_tm

def rand_machine(rnd):
    parts = []
    for s in range(4):
        p = ''
        for b in range(2):
            p += '%d%s%s' % (rnd.randrange(2), rnd.choice('LR'), 'ABCD'[rnd.randrange(4)])
        parts.append(p)
    return '_'.join(parts)

def rand_side(rnd, vars_):
    items = []
    for _ in range(rnd.randint(0, 3)):
        if rnd.random() < 0.5:
            items.append(('b', rnd.randrange(2)))
        else:
            w = tuple(rnd.randrange(2) for _ in range(rnd.randint(1, 3)))
            v = rnd.choice(vars_)
            e = Expr(rnd.randint(0, 2), {v: rnd.randint(1, 2)})
            items.append(('r', w, e))
    return items

def concrete(c, vals):
    s = {k: Expr(v) for k, v in vals.items()}
    cc = c.subst(s)
    def bits(items):
        out = []
        for it in items:
            if it[0] == 'b': out.append(it[1])
            else: out.extend(list(it[1]) * it[2].c)
        return out
    L = bits(cc.L)[::-1]; R = bits(cc.R)
    tape = {i - len(L): b for i, b in enumerate(L)}; tape.update({i: b for i, b in enumerate(R)})
    head = 0 if cc.d == 1 else -1
    return tape, head, cc.q

def norm_tape(tape, head):
    return tuple(sorted(k - head for k, v in tape.items() if v))

def run(seed):
    rnd = random.Random(seed)
    m = rand_machine(rnd); T = parse_tm(m); ck = Checker(m)
    vars_ = ['a', 'b']
    c0 = Config(rand_side(rnd, vars_), rand_side(rnd, vars_), True, True, rnd.randrange(4), rnd.choice((1, -1)))
    c = c0.copy(); steps = Expr(0); nops = 0
    for _ in range(rnd.randint(1, 30)):
        kind = rnd.random()
        try:
            if kind < 0.15:
                c.L = K.regroup(c.L); c.R = K.regroup(c.R); continue
            side, inf = ck.facing(c)
            if kind < 0.55 and side and side[0][0] == 'r':
                word, e = side[0][1], side[0][2]
                saved = c.copy()
                n1 = ck.chain(c)
                # steps of a chain: (local steps per copy) * exponent
                per = n1 // e.c if e.c else None
                # recompute per-copy local steps directly
                per = local_steps(T, saved.q, word, saved.d)
                steps = steps + e.scale(per)
            else:
                ck.single_step(c); steps = steps + 1
            nops += 1
        except CheckError:
            break
    if nops == 0: return None
    for _ in range(5):
        vals = {v: rnd.randint(0, 5) for v in vars_}
        tape, h, q = concrete(c0, vals)
        n = steps.subst({k: Expr(v) for k, v in vals.items()}).c
        for i in range(n):
            tr = T[(q, tape.get(h, 0))]
            if tr is None: return 'halt?'
            w, mv, nq = tr; tape[h] = w; h += mv; q = nq
        t2, h2, q2 = concrete(c, vals)
        if q != q2 or norm_tape(tape, h) != norm_tape(t2, h2):
            return 'MISMATCH seed=%d vals=%r\n start %r\n end   %r' % (seed, vals, c0, c)
    return 'ok'

def local_steps(T, q, word, d):
    cells = list(word); pos = 0; n = 0
    while 0 <= pos < len(cells):
        w, mv, nq = T[(q, cells[pos])]; cells[pos] = w; pos += mv * d; q = nq; n += 1
    return n

if __name__ == '__main__':
    from collections import Counter
    cnt = Counter(); bad = []
    for seed in range(int(sys.argv[1]) if len(sys.argv) > 1 else 3000):
        r = run(seed)
        cnt[r if r in (None, 'ok', 'halt?') else 'BAD'] += 1
        if r not in (None, 'ok', 'halt?'): bad.append(r)
    print(dict(cnt))
    for b in bad[:5]: print(b)
    print('failures:', len(bad))

def norm_test(seeds=3000):
    """normalize(items, inf) must denote the same string as items for random instantiations."""
    bad = 0
    for seed in range(seeds):
        rnd = random.Random(10**6 + seed)
        items = []
        for _ in range(rnd.randint(1, 6)):
            if rnd.random() < 0.5: items.append(('b', rnd.randrange(2)))
            else:
                w = tuple(rnd.randrange(2) for _ in range(rnd.randint(1, 4)))
                e = Expr(rnd.randint(0, 2), {rnd.choice('ab'): rnd.randint(1, 2)})
                items.append(('r', w, e))
        inf = rnd.random() < 0.5
        nn = K.normalize(items, inf)
        for _ in range(4):
            vals = {'a': Expr(rnd.randint(0, 4)), 'b': Expr(rnd.randint(0, 4))}
            def bits(it):
                out = []
                for x in it:
                    if x[0] == 'b': out.append(x[1])
                    else: out.extend(list(x[1]) * x[2].subst(vals).c)
                return out
            b1 = bits(items); b2 = bits(nn)
            if inf:
                while b1 and b1[-1] == 0: b1.pop()
                while b2 and b2[-1] == 0: b2.pop()
            if b1 != b2:
                bad += 1; print('NORM MISMATCH', items, inf, nn, vals); break
    return bad

if __name__ == '__main__':
    print('normalize failures:', norm_test())
