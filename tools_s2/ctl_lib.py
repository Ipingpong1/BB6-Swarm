"""
ctl_lib.py -- search-side helpers for macro-block CTL certificates (format ctl-macro-v1, see
check_ctl.py for the semantics).  NOT trusted: every certificate produced is re-verified by
check_ctl.py, which shares no code with this module.
"""
import json


def parse_machine(text):
    groups = text.strip().split("_")
    n = len(groups)
    delta = {}
    for q, g in enumerate(groups):
        for b in range(2):
            t = g[3 * b:3 * b + 3]
            if "-" in t or not (0 <= ord(t[2]) - 65 < n):
                delta[q, b] = None
            else:
                delta[q, b] = (int(t[0]), 1 if t[1] == "R" else -1, ord(t[2]) - 65)
    return n, delta


def macro_table(delta, nstates, k):
    """head index hidx = (q*2 + side)*A + a  ->  ('HALT',) | ('LOOP',) | ('R'|'L', q2, a2)"""
    A = 1 << k
    tab = []
    for q0 in range(nstates):
        for side in range(2):
            for a in range(A):
                cells = [(a >> (k - 1 - i)) & 1 for i in range(k)]
                q, pos = q0, (0 if side == 0 else k - 1)
                seen = set()
                res = None
                while res is None:
                    key = (q, pos, tuple(cells))
                    if key in seen:
                        res = ("LOOP",)
                        break
                    seen.add(key)
                    t = delta[q, cells[pos]]
                    if t is None:
                        res = ("HALT",)
                        break
                    cells[pos] = t[0]
                    pos += t[1]
                    q = t[2]
                    if pos >= k or pos < 0:
                        a2 = 0
                        for c in cells:
                            a2 = 2 * a2 + c
                        res = ("R" if pos >= k else "L", q, a2)
                tab.append(res)
    return tab


def hidx(q, side, a, k):
    return (q * 2 + side) * (1 << k) + a


def hdec(h, k):
    A = 1 << k
    return h // (2 * A), (h // A) % 2, h % A


def closure(tab, k, left, right, start=(0, None, 0), limit=None):
    """Minimal accepted set containing `start` = (s, hidx, r), closed under the macro step.
    Returns (acc_set, None) or (None, offending tuple) if a HALT head becomes accepted."""
    A = 1 << k
    n, m = len(left), len(right)
    # predecessor maps
    predR = [[] for _ in range(m)]  # predR[R1] = [(r, x)] with right[r][x] == R1
    for r in range(m):
        for x in range(A):
            predR[right[r][x]].append((r, x))
    predL = [[] for _ in range(n)]
    for s in range(n):
        for y in range(A):
            predL[left[s][y]].append((s, y))
    acc = set()
    work = [start]
    acc.add(start)
    while work:
        s, h, r = work.pop()
        res = tab[h]
        if res[0] == "LOOP":
            continue
        if res[0] == "HALT":
            return None, (s, h, r)
        d, q2, a2 = res
        new = []
        if d == "R":
            t = left[s][a2]
            for (r0, x) in predR[r]:
                new.append((t, (q2 * 2 + 0) * A + x, r0))
            if r == 0:
                new.append((t, (q2 * 2 + 0) * A + 0, 0))
        else:
            r2 = right[r][a2]
            for (s0, y) in predL[s]:
                new.append((s0, (q2 * 2 + 1) * A + y, r2))
            if s == 0:
                new.append((0, (q2 * 2 + 1) * A + 0, r2))
        for e in new:
            if e not in acc:
                acc.add(e)
                work.append(e)
    return acc, None


def make_cert(machine, k, left, right, acc, start_steps=0, side="L", extra=None):
    accl = []
    for (s, h, r) in sorted(acc):
        q, sd, a = hdec(h, k)
        accl.append([s, q, sd, a, r])
    c = {"format": "ctl-macro-v1", "machine": machine, "k": k,
         "start": {"steps": start_steps, "side": side},
         "left": [list(row) for row in left], "right": [list(row) for row in right],
         "accept": accl}
    if extra:
        c["search"] = extra
    return c


def start_tuple(delta, k, left, right, steps=0, side="L"):
    """Mirror of check_ctl.start_word; returns (s, hidx, r) or None if halts."""
    tape, pos, q = {}, 0, 0
    for _ in range(steps):
        t = delta[q, tape.get(pos, 0)]
        if t is None:
            return None
        tape[pos] = t[0]
        pos += t[1]
        q = t[2]
    sd = 0 if side == "L" else 1
    base = pos if sd == 0 else pos - (k - 1)

    def blk(i):
        a = 0
        for j in range(k):
            a = 2 * a + tape.get(base + i * k + j, 0)
        return a
    ones = [p for p, c in tape.items() if c == 1]
    lo = min([(p - base) // k for p in ones] + [0])
    hi = max([(p - base) // k for p in ones] + [0])
    s = 0
    for i in range(lo, 0):
        s = left[s][blk(i)]
    r = 0
    for i in range(hi, 0, -1):
        r = right[r][blk(i)]
    return (s, hidx(q, sd, blk(0), k), r)
