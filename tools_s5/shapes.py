"""shapes.py: group low-complexity record-event tapes (output of tools_s5/simple) by shape and look
for clean exponent recurrences.  Exploration only.
usage: python3 shapes.py <dir of id.txt files> [min_occ]
"""
import sys, os, re
from fractions import Fraction

def parse(line):
    p = line.split()
    if len(p) < 4 or not p[0].isdigit(): return None
    t, w, side = int(p[0]), int(p[1]), p[2]
    toks = p[3:]
    shape = []
    exps = []
    for tk in toks:
        m = re.match(r'(\*?)\((\d+)\)\^(\d+)(\d?)$', tk)
        if m:
            shape.append('%s(%s)^#%s' % (m.group(1), m.group(2), m.group(4)))
            exps.append(int(m.group(3)))
        else:
            shape.append(tk)
    return t, w, side, ' '.join(shape), exps

def fit(seq):
    """fit a_{k+1} = p a_k + q exactly on the whole seq (rational p,q). returns (p,q,ok_count)"""
    if len(seq) < 3: return None
    best = None
    seq = seq[-60:]
    for i in list(range(0, len(seq) - 2, max(1, (len(seq) - 2) // 6)))[:7]:
        a, b, c = seq[i], seq[i+1], seq[i+2]
        if a == b: continue
        p = Fraction(c - b, b - a)
        q = b - p * a
        ok = sum(1 for k in range(len(seq) - 1) if seq[k+1] == p * seq[k] + q)
        if best is None or ok > best[2]: best = (p, q, ok)
    return best

def main():
    d = sys.argv[1]
    mo = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    ids = {}
    for line in open('/home/user/bb6-swarm/holdout.txt'):
        i, m = line.split(); ids[i] = m
    rows = []
    for f in sorted(os.listdir(d)):
        mid = f[:-4]
        groups = {}
        for line in open(os.path.join(d, f)):
            r = parse(line)
            if not r: continue
            t, w, side, shape, exps = r
            groups.setdefault((side, shape), []).append((t, exps))
        for (side, shape), occ in groups.items():
            if len(occ) < mo: continue
            # dominant exponent = the one that grows most
            n = len(occ[0][1])
            if n == 0: continue
            for j in range(n):
                seq = [e[j] for _, e in occ]
                if seq[-1] < 30: continue
                fr = fit(seq)
                if not fr: continue
                p, q, ok = fr
                frac = ok / (len(seq) - 1)
                rows.append((frac, p, q, len(seq), mid, side, shape, j, seq[:8], seq[-3:]))
    rows.sort(key=lambda r: (-r[0], -r[3]))
    for r in rows:
        frac, p, q, L, mid, side, shape, j, s0, s1 = r
        if p == 1: continue      # linear (bouncer-like) -- skip
        print('%.2f p=%s q=%s n=%d id=%s %s exp#%d %s ... %s | %s' % (frac, p, q, L, mid, side, j, s0, s1, shape[:150]))

main()
