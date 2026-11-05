"""autofam.py: guess a symcheck certificate (families only, no lemmas) from a simulation.
Exploration / test-harness only: it may emit wrong certificates; symcheck must reject those.

usage: python3 autofam.py <machine> <steps> [maxblk] > cert.json
Families: record-event configurations (head just moved onto a new cell), greedily block-compressed;
configurations with the same shape are merged and exponents that vary become variables with lower
bound = smallest observed value (minus slack 0).
"""
import sys, json

def parse(m):
    rows = m.split('_'); T = {}
    for s, row in enumerate(rows):
        for r in range(2):
            tr = row[3*r:3*r+3]
            T[(s, r)] = None if tr[2] in '-ZH' else (int(tr[0]), 1 if tr[1] == 'R' else -1, ord(tr[2]) - 65)
    return T

def compress(s, maxblk):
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

def guess(m, steps, maxblk=3, keep=200):
    T = parse(m)
    tape = {}; pos = 0; st = 0; lo = hi = 0
    recs = []
    for t in range(1, steps + 1):
        a = tape.get(pos, 0); tr = T[(st, a)]
        if tr is None:
            return {'machine': m, 'note': 'halts at %d' % t}
        b, d, ns = tr; tape[pos] = b; pos += d; st = ns
        if pos < lo or pos > hi:
            lo = min(lo, pos); hi = max(hi, pos)
            s = ''.join(str(tape.get(i, 0)) for i in range(lo, hi + 1))
            k = pos - lo
            L = compress(s[:k], maxblk); R = compress(s[k:], maxblk)
            recs.append((t, st, L, R))
    recs = recs[-keep:]
    groups = {}
    for t, st, L, R in recs:
        key = (st, tuple((w, c >= 2) for w, c in L), tuple((w, c >= 2) for w, c in R))
        groups.setdefault(key, []).append((t, L, R))
    fams = {}
    base = None
    for gi, (key, occ) in enumerate(groups.items()):
        if len(occ) < 3: continue
        st = key[0]
        var = [0]
        def side(idx, part):
            toks = []
            for j in range(len(occ[0][idx])):
                w = occ[0][idx][j][0]
                vals = [o[idx][j][1] for o in occ]
                if len(set(vals)) == 1:
                    toks.append('(%s)^{%d}' % (w, vals[0]))
                else:
                    v = '%s%d' % (part, j)
                    fam_vars[v] = min(vals)
                    toks.append('(%s)^{%s}' % (w, v))
            return toks
        fam_vars = {}
        Ls = side(1, 'l'); Rs = side(2, 'r')
        cfg = '$ ' + ' '.join(Ls) + ' %s> ' % 'ABCDEFGH'[st] + ' '.join(Rs) + ' $'
        name = 'F%d' % gi
        fams[name] = {'config': ' '.join(cfg.split()), 'vars': fam_vars}
        if base is None or occ[0][0] < base: base = occ[0][0]
    return {'machine': m, 'base_steps': base or 0, 'budget': 20000, 'families': fams}

if __name__ == '__main__':
    m = sys.argv[1]; steps = int(float(sys.argv[2])); maxblk = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    print(json.dumps(guess(m, steps, maxblk), indent=1))
