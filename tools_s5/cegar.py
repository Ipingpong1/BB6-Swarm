"""cegar.py: automatic search for an edge-configuration family closure, verified by symcheck.py.

  python3 cegar.py <machine> [sim_steps] [max_iter]     -> prints result; writes cert on success

Families are full-tape configurations with the head at the edge of the visited region
(L S> 0^inf  or  0^inf <S R).  Start: shapes of the last edge events of a direct simulation.
Loop: symcheck (goal_mode=edge) symbolically executes every family to its next edge configuration;
if that configuration matches no family, it is generalised (each symbolic exponent becomes a fresh
variable whose lower bound is the provable minimum) and merged into a family of the same shape
(differing constants become variables), and the check is repeated.
Whatever this search does, the only thing that certifies anything is symcheck.check() succeeding
on the final certificate (the certificate is re-checked from scratch at the end).
"""
import sys, os, io, json, contextlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import symcheck as S

MAXBLK = 4

def compress(s, maxblk=MAXBLK):
    out = []; i = 0
    while i < len(s):
        best = (1, 1, s[i])
        for L in range(1, maxblk + 1):
            blk = s[i:i+L]
            if len(blk) < L: break
            c = 1
            while s[i + c*L: i + (c+1)*L] == blk: c += 1
            if c >= 2 and c * L > best[0]: best = (c * L, c, blk)
        cov, c, blk = best
        out.append((blk, c)); i += cov
    return out

def side_tokens(items, maxblk=MAXBLK):
    """symcheck side items -> list of (word, int | Lin) with concrete runs re-blocked"""
    out = []; buf = ''
    for w, e in items:
        if S.is_concrete((w, e)):
            buf += w
        else:
            if buf: out.extend(compress(buf, maxblk)); buf = ''
            out.append((w, e))
    if buf: out.extend(compress(buf, maxblk))
    return out

class Fam:
    def __init__(self, state, head, L, R, vars_):
        self.state, self.head, self.L, self.R, self.vars = state, head, L, R, vars_
    def shape(self):
        k = lambda toks: tuple((w, isinstance(e, str) or e >= 2) for w, e in toks)
        return (self.state, self.head, k(self.L), k(self.R))
    def config(self):
        def tok(w, e):
            return '(%s)^{%s}' % (w, e)
        st = 'ABCDEFGH'[self.state]
        h = '%s>' % st if self.head == '>' else '<%s' % st
        return ' '.join(['$'] + [tok(w, e) for w, e in self.L] + [h] + [tok(w, e) for w, e in self.R] + ['$'])

def lin_min(e, bounds):
    m = e.c
    for v, x in e.k.items():
        if x < 0: return None
        m += x * bounds[v]
    return m

def generalize(cfg, bounds):
    """symbolic edge config -> Fam with fresh variables (relations between exponents forgotten)"""
    cnt = [0]; vars_ = {}
    def conv(items):
        toks = []
        for w, e in side_tokens(items):
            if isinstance(e, int):
                toks.append((w, e))
            else:
                m = lin_min(e, bounds)
                if m is None: return None
                v = 'x%d' % cnt[0]; cnt[0] += 1
                vars_[v] = m
                toks.append((w, v))
        return toks
    L = conv(cfg.L); R = conv(cfg.R)
    if L is None or R is None: return None
    return Fam(cfg.state, cfg.head, L, R, vars_)

def merge(f, g):
    """f, g same shape -> generalisation of both"""
    vars_ = {}; cnt = [0]
    def val(e, fam):
        return fam.vars[e] if isinstance(e, str) else e
    def m(tf, tg):
        out = []
        for (w, ef), (_, eg) in zip(tf, tg):
            if isinstance(ef, int) and isinstance(eg, int) and ef == eg:
                out.append((w, ef))
            else:
                v = 'x%d' % cnt[0]; cnt[0] += 1
                vars_[v] = min(val(ef, f), val(eg, g))
                out.append((w, v))
        return out
    return Fam(f.state, f.head, m(f.L, g.L), m(f.R, g.R), vars_)

def same_or_more_general(f, g):
    """does f already cover g (same shape, f's tokens are variables or equal constants, bounds ok)?"""
    if f.shape() != g.shape(): return False
    for tf, tg in ((f.L, g.L), (f.R, g.R)):
        for (w, ef), (_, eg) in zip(tf, tg):
            if isinstance(ef, int):
                if not (isinstance(eg, int) and eg == ef): return False
            else:
                lo = g.vars[eg] if isinstance(eg, str) else eg
                if f.vars[ef] > lo: return False
    return True

def edge_fams(m, steps, keep=40):
    """families from the last `keep` edge events (exact replay to get tapes)"""
    T = S.parse_machine(m)
    tape = {}; pos = 0; st = 0; lo = hi = 0
    recs = []
    for t in range(1, steps + 1):
        tr = T[(st, tape.get(pos, 0))]
        if tr is None: return None, t
        b, d, ns = tr; tape[pos] = b; pos += 1 if d == 'R' else -1; st = ns
        if pos < lo or pos > hi:
            lo = min(lo, pos); hi = max(hi, pos)
            if t > steps * 0.5:
                s = ''.join(str(tape.get(i, 0)) for i in range(lo, hi + 1))
                if pos == hi: recs.append((t, Fam(st, '>', compress(s[:-1]), [], {})))
                else: recs.append((t, Fam(st, '<', [], compress(s[1:]), {})))
                if len(recs) > keep: recs.pop(0)
    fams = []
    for t, f in recs:
        for i, g in enumerate(fams):
            if g.shape() == f.shape():
                fams[i] = merge(g, f); break
        else:
            fams.append(f)
    base = recs[-1][0] if recs else None
    return fams, base

def cert_of(m, fams, base, budget):
    return {'machine': m, 'base_steps': base, 'budget': budget, 'goal_mode': 'edge',
            'families': {'F%d' % i: {'config': f.config(), 'vars': f.vars} for i, f in enumerate(fams)}}

def run(m, steps=20000, max_iter=60, budget=4000, verbose=False):
    r = edge_fams(m, steps)
    if r[0] is None: return 'HALTS at %d' % r[1], None
    fams, base = r
    if not fams: return 'no edge events', None
    for it in range(max_iter):
        cert = cert_of(m, fams, base, budget)
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                S.check(cert)
            # independent re-check from the serialised certificate
            cert2 = json.loads(json.dumps(cert))
            with contextlib.redirect_stdout(io.StringIO()):
                S.check(cert2)
            return 'VERIFIED (%d families, %d iterations)' % (len(fams), it), cert
        except S.Unmatched as u:
            g = generalize(u.cfg, u.bounds)
            if g is None: return 'generalisation failed (negative coefficient) at iter %d' % it, None
            for i, f in enumerate(fams):
                if f.shape() == g.shape():
                    if same_or_more_general(f, g):
                        return 'stuck: family already covers unmatched config (matcher incompleteness) %s' % g.config(), None
                    fams[i] = merge(f, g); break
            else:
                fams.append(g)
            if len(fams) > 40: return 'too many families', None
            if verbose: print('iter', it, 'families', len(fams), 'added/merged', g.config()[:150])
        except S.CheckError as e:
            return 'FAILED: %s' % str(e)[:300], None
        except RecursionError:
            return 'FAILED: recursion', None
    return 'iteration limit', None

if __name__ == '__main__':
    m = sys.argv[1]
    steps = int(float(sys.argv[2])) if len(sys.argv) > 2 else 20000
    it = int(sys.argv[3]) if len(sys.argv) > 3 else 60
    res, cert = run(m, steps, it, verbose='-v' in sys.argv)
    print(m, res)
    if cert and '-o' in sys.argv:
        out = sys.argv[sys.argv.index('-o') + 1]
        json.dump(cert, open(out, 'w'), indent=1)
