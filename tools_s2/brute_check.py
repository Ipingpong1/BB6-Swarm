#!/usr/bin/env python3
"""
brute_check.py -- brute-force cross-check of a ctl-macro-v1 certificate, by explicit enumeration
of macro words (u, h, v) with |u|, |v| <= N blocks and explicit cell-level TM simulation.

Independent re-implementation (shares no code with check_ctl.py) used to TEST the checker:
if N >= max(|left|, |right|), the brute-force verdict must coincide with check_ctl's verdict,
because every reachable DFA state is reachable by a word of length < |DFA|.
"""
import itertools
import json
import sys


def parse(text):
    rows = text.strip().split("_")
    tr = {}
    for q, g in enumerate(rows):
        for b in (0, 1):
            t = g[3 * b:3 * b + 3]
            if "-" in t or not ("A" <= t[2] <= chr(ord("A") + len(rows) - 1)):
                tr[q, b] = None
            else:
                tr[q, b] = (int(t[0]), {"L": -1, "R": 1}[t[1]], ord(t[2]) - 65)
    return len(rows), tr


def to_cells(letter, k):
    return [int(c) for c in format(letter, "0%db" % k)]


def in_lang(cert, u, h, v):
    s = 0
    for x in u:
        s = cert["left"][s][x]
    r = 0
    for x in v[::-1]:
        r = cert["right"][r][x]
    return [s, h[0], h[1], h[2], r] in cert["_acc"]


def explicit_step(tr, k, u, h, v, limit):
    """Explicit cell tape; run TM until head leaves the head block.  Returns successor word,
    or 'HALT', or 'LOOP' (no exit within `limit` steps, limit > #inner configurations)."""
    q, side, a = h
    cells = []
    for x in u:
        cells += to_cells(x, k)
    hb = len(cells)
    cells += to_cells(a, k)
    for x in v:
        cells += to_cells(x, k)
    # pad one zero block each side so the exit position exists
    cells = [0] * k + cells + [0] * k
    hb += k
    pos = hb if side == 0 else hb + k - 1
    for _ in range(limit):
        if pos < hb or pos >= hb + k:
            break
        t = tr[q, cells[pos]]
        if t is None:
            return "HALT"
        cells[pos] = t[0]
        pos += t[1]
        q = t[2]
    else:
        return "LOOP"
    nb = len(cells) // k
    blocks = [int("".join(map(str, cells[i * k:(i + 1) * k])), 2) for i in range(nb)]
    hi = pos // k
    # exited to the right -> head on the left-most cell of the new block (side 0);
    # exited to the left  -> right-most cell (side 1).  (For k=1 both are the same cell.)
    side2 = 0 if pos >= hb + k else 1
    assert (side2 == 0 and pos % k == 0) or (side2 == 1 and pos % k == k - 1)
    # strip: original word occupied blocks 1..nb-2; keep blocks that were part of the word or the
    # new head block (extension by exactly one zero block when leaving the word)
    lo_keep = min(1, hi)
    hi_keep = max(nb - 2, hi)
    u2 = blocks[lo_keep:hi]
    v2 = blocks[hi + 1:hi_keep + 1]
    return u2, (q, side2, blocks[hi]), v2


def brute(cert, N):
    nst, tr = parse(cert["machine"])
    k = cert["k"]
    A = 1 << k
    cert["_acc"] = [list(map(int, e)) for e in cert["accept"]]
    limit = nst * k * A + 5
    words = [list(w) for n in range(N + 1) for w in itertools.product(range(A), repeat=n)]
    for q in range(nst):
        for side in (0, 1):
            for a in range(A):
                h = (q, side, a)
                for u in words:
                    for v in words:
                        if not in_lang(cert, u, h, v):
                            continue
                        res = explicit_step(tr, k, u, h, v, limit)
                        if res == "HALT":
                            return False, "halting word in L: %r %r %r" % (u, h, v)
                        if res == "LOOP":
                            continue
                        u2, h2, v2 = res
                        if not in_lang(cert, u2, h2, v2):
                            return False, "not closed: %r %r %r -> %r %r %r" % (u, h, v, u2, h2, v2)
    # start word: explicit simulation, then cut
    st = cert.get("start", {"steps": 0, "side": "L"})
    tape, pos, q = {}, 0, 0
    for _ in range(st["steps"]):
        t = tr[q, tape.get(pos, 0)]
        if t is None:
            return False, "halts in prefix"
        tape[pos] = t[0]
        pos += t[1]
        q = t[2]
    base = pos if st["side"] == "L" else pos - k + 1
    nz = [p for p in tape if tape[p]]
    lo = min([(p - base) // k for p in nz] + [0])
    hi = max([(p - base) // k for p in nz] + [0])
    blk = lambda i: int("".join(str(tape.get(base + i * k + j, 0)) for j in range(k)), 2)
    u = [blk(i) for i in range(lo, 0)]
    v = [blk(i) for i in range(1, hi + 1)]
    if not in_lang(cert, u, (q, 0 if st["side"] == "L" else 1, blk(0)), v):
        return False, "start not in L"
    return True, "ok"


if __name__ == "__main__":
    cert = json.load(open(sys.argv[1]))
    N = int(sys.argv[2]) if len(sys.argv) > 2 else max(len(cert["left"]), len(cert["right"]))
    print(brute(cert, N))
