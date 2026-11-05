#!/usr/bin/env python3
"""Print run-length-compressed tape (period-1 and period-2 runs) each time the head reaches a new
left or right record.  python3 rle_trace.py MACHINE STEPS [EVERY]"""
import sys, re
def rle(cells):
    s = "".join(map(str, cells))
    out = []
    i = 0
    while i < len(s):
        best = (1, 1, s[i])
        for p in (1, 2, 3, 4):
            blk = s[i:i + p]
            if len(blk) < p: break
            n = 1
            while s[i + n * p:i + (n + 1) * p] == blk: n += 1
            if n * p > best[0] * best[1] and n >= 3: best = (n, p, blk)
        n, p, blk = best
        out.append(blk if n == 1 else "(%s)^%d" % (blk, n) if p > 1 else "%s^%d" % (blk, n))
        i += n * p
    return " ".join(out)
m, T = sys.argv[1], int(sys.argv[2])
every = int(sys.argv[3]) if len(sys.argv) > 3 else 1
g = m.split("_"); tape = {}; pos = 0; q = 0; lo = hi = 0; cnt = 0
for t in range(T):
    b = tape.get(pos, 0); x = g[q][3*b:3*b+3]
    if "-" in x: print("HALT", t); break
    tape[pos] = int(x[0]); pos += 1 if x[1] == "R" else -1; q = ord(x[2]) - 65
    if pos < lo or pos > hi:
        side = "L" if pos < lo else "R"
        lo, hi = min(lo, pos), max(hi, pos); cnt += 1
        if cnt % every == 0:
            print(t, side, "ABCDEF"[q], rle([tape.get(i, 0) for i in range(lo, hi + 1)]))
