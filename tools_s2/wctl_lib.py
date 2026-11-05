"""
wctl_lib.py -- search side for weighted macro CTL certificates (wctl-macro-v1, see check_wctl.py).
Untrusted: certificates are verified by check_wctl.py.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ctl_lib
from check_wctl import weight_ranges  # range computation is the checker's (it is what gets checked)

INF = float("inf")


def wclosure(tab, k, left, right, wl, wr, start, W0, widen_after=6, max_tuples=400000):
    """start = (s, hidx, r), W0 = exact start weight.  Returns (intervals dict, None) or
    (None, reason)."""
    A = 1 << k
    RL, rngL = weight_ranges(left, wl)
    RR, rngR = weight_ranges(right, wr)
    predR = {r: [] for r in RR}
    for r in RR:
        for x in range(A):
            predR[right[r][x]].append((r, x))
    predL = {s: [] for s in RL}
    for s in RL:
        for y in range(A):
            predL[left[s][y]].append((s, y))
    I = {start: (W0, W0)}
    upd = {}
    work = [start]
    inwork = {start}

    def add(tup, lo, hi):
        if lo > hi:
            return
        cur = I.get(tup)
        if cur is None:
            I[tup] = (lo, hi)
        else:
            nlo, nhi = min(cur[0], lo), max(cur[1], hi)
            if (nlo, nhi) == cur:
                return
            c = upd.get(tup, 0) + 1
            upd[tup] = c
            if c > widen_after:
                if nlo < cur[0]:
                    nlo = -INF
                if nhi > cur[1]:
                    nhi = INF
            I[tup] = (nlo, nhi)
        if tup not in inwork:
            inwork.add(tup)
            work.append(tup)

    while work:
        if len(I) > max_tuples:
            return None, "too many tuples"
        tup = work.pop()
        inwork.discard(tup)
        s, h, r = tup
        lo, hi = I[tup]
        res = tab[h]
        if res[0] == "LOOP":
            continue
        if res[0] == "HALT":
            if max(lo, rngL[s][0] + rngR[r][0]) <= min(hi, rngL[s][1] + rngR[r][1]):
                return None, ("halt", tup, (lo, hi))
            continue
        d, q2, a2 = res
        if d == "R":
            t = left[s][a2]
            for (r0, x) in predR[r]:
                glo = rngL[s][0] + rngR[r0][0] + wr[r0][x]
                ghi = rngL[s][1] + rngR[r0][1] + wr[r0][x]
                dd = wl[s][a2] - wr[r0][x]
                add((t, (q2 * 2) * A + x, r0), max(lo, glo) + dd, min(hi, ghi) + dd)
            if r == 0:
                add((t, (q2 * 2) * A + 0, 0), max(lo, rngL[s][0]) + wl[s][a2], min(hi, rngL[s][1]) + wl[s][a2])
        else:
            r2 = right[r][a2]
            for (s0, y) in predL[s]:
                glo = rngL[s0][0] + rngR[r][0] + wl[s0][y]
                ghi = rngL[s0][1] + rngR[r][1] + wl[s0][y]
                dd = wr[r][a2] - wl[s0][y]
                add((s0, (q2 * 2 + 1) * A + y, r2), max(lo, glo) + dd, min(hi, ghi) + dd)
            if s == 0:
                add((0, (q2 * 2 + 1) * A + 0, r2), max(lo, rngR[r][0]) + wr[r][a2], min(hi, rngR[r][1]) + wr[r][a2])
    return I, None


def make_wcert(machine, k, left, right, wl, wr, I, steps=0, side="L"):
    acc = []
    for (s, h, r), (lo, hi) in sorted(I.items()):
        q, sd, a = ctl_lib.hdec(h, k)
        acc.append([s, q, sd, a, r, None if lo == -INF else int(lo), None if hi == INF else int(hi)])
    return {"format": "wctl-macro-v1", "machine": machine, "k": k, "start": {"steps": steps, "side": side},
            "left": left, "right": right, "wleft": wl, "wright": wr, "accept": acc}


def start_tw(delta, k, left, right, wl, wr, steps=0, side="L"):
    """start tuple and exact weight (mirrors check_ctl.start_word)."""
    from check_ctl import start_word
    nst = max(q for q, b in delta) + 1
    u, h, v = start_word(nst, delta, k, steps, 0 if side == "L" else 1)
    s, W = 0, 0
    for x in u:
        W += wl[s][x]
        s = left[s][x]
    r = 0
    for x in reversed(v):
        W += wr[r][x]
        r = right[r][x]
    return (s, ctl_lib.hidx(h[0], h[1], h[2], k), r), W
