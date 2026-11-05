"""view.py: pretty-print snap.c output with greedy block compression. usage: snap ... | python3 view.py [maxblk]"""
import sys
sys.path.insert(0, __file__.rsplit('/',1)[0])
maxblk = int(sys.argv[1]) if len(sys.argv) > 1 else 8
def comp(s):
    out = []; i = 0
    while i < len(s):
        best = (1, 1, s[i])
        for L in range(1, maxblk + 1):
            blk = s[i:i+L]
            if len(blk) < L: break
            c = 1
            while s[i + c*L: i + (c+1)*L] == blk: c += 1
            if c >= 3 and c * L > best[0]: best = (c * L, c, blk)
        cov, c, blk = best
        if c == 1 and out and not out[-1].startswith('('): out[-1] += blk
        else: out.append(blk if c == 1 else '(%s)^%d' % (blk, c))
        i += cov
    return ' '.join(out)
for line in sys.stdin:
    p = line.split()
    if len(p) < 6: print(line.strip()); continue
    t, w, sd, st, hp, s = p[0], p[1], p[2], p[3], int(p[4]), p[5]
    print(t, w, sd, (comp(s[:hp]) + ' [%s>%s] ' % (st, s[hp]) + comp(s[hp+1:])).strip())
