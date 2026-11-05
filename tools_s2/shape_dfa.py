#!/usr/bin/env python3
"""
shape_dfa.py -- data-driven LEFT DFAs from observed tape shapes (k = 1), completed by pds_complete.

Sample the left half (leftmost nonzero cell .. cell left of the head) during a simulation, tokenize
greedily from the left into literal cells and repetitions w+ (|w| <= 4, >= 2 copies), insert the
token sequences into a trie (read from the left end: the far-left structure is the stable part), turn
the trie into an NFA over {0,1} (w+ = w then a w-loop), allow leading zeros, and determinize.
Words that match no observed shape fall into the empty-set state (a sink).  Optionally take the
product with a j-gram of the last cells.  The DFA is only a *guess*; pds_complete decides whether
any right side works and every certificate is verified by check_ctl.

    python3 shape_dfa.py MACHINE [T] [every] [j]
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ctl_lib
import pds_complete
import check_ctl


def tokenize(cells, minrep=2, maxp=4):
    out = []
    i = 0
    n = len(cells)
    while i < n:
        best = None
        for p in range(1, maxp + 1):
            if i + 2 * p > n:
                break
            w = cells[i:i + p]
            e = 1
            while cells[i + e * p:i + (e + 1) * p] == w:
                e += 1
            if e >= minrep and (best is None or e * p > best[0] * len(best[1])):
                best = (e, w)
        if best and best[0] * len(best[1]) >= 3:
            out.append(("rep", tuple(best[1])))
            i += best[0] * len(best[1])
        else:
            out.append(("lit", cells[i]))
            i += 1
    return tuple(out)


def sample_shapes(machine, T=200000, every=97, mirror=False):
    m = pds_complete.mirror(machine) if mirror else machine
    ns, de = ctl_lib.parse_machine(m)
    tape, pos, q = {}, 0, 0
    lo = 0
    shapes = set()
    for t in range(T):
        tr = de[q, tape.get(pos, 0)]
        if tr is None:
            break
        tape[pos] = tr[0]
        pos += tr[1]
        q = tr[2]
        lo = min(lo, pos)
        if t % every == 0:
            cells = [tape.get(i, 0) for i in range(lo, pos)]
            while cells and cells[0] == 0:
                cells.pop(0)
            shapes.add(tokenize(cells))
    return shapes


MAX_STATES = 20000


def shapes_to_dfa(shapes, max_states=None):
    if max_states is None:
        max_states = MAX_STATES
    # NFA: state 0 = start (0-loop for leading zeros); trie over tokens
    trans = {}   # (state, bit) -> set(states)
    nxt = [1]

    def new():
        nxt[0] += 1
        return nxt[0] - 1

    def add(a, b, c):
        trans.setdefault((a, b), set()).add(c)
    add(0, 0, 0)
    trie = {}
    for sh in shapes:
        node = 0
        for tok in sh:
            key = (node, tok)
            if key not in trie:
                if tok[0] == "lit":
                    s2 = new()
                    add(node, tok[1], s2)
                else:
                    w = tok[1]
                    cur = node
                    for b in w[:-1]:
                        s2 = new(); add(cur, b, s2); cur = s2
                    end = new()
                    add(cur, w[-1], end)
                    cur = end
                    for b in w[:-1]:  # loop end --w--> end
                        s2 = new(); add(cur, b, s2); cur = s2
                    add(cur, w[-1], end)
                    s2 = end
                trie[key] = s2
            node = trie[key]
    # subset construction
    start = frozenset([0])
    idx = {start: 0}
    order = [start]
    rows = []
    i = 0
    while i < len(order):
        S = order[i]
        row = []
        for b in (0, 1):
            U = set()
            for s in S:
                U |= trans.get((s, b), set())
            U = frozenset(U)
            if U not in idx:
                idx[U] = len(order)
                order.append(U)
                if len(order) > max_states:
                    raise MemoryError("shape dfa too big")
            row.append(idx[U])
        rows.append(row)
        i += 1
    return rows


def product_ngram(D, j):
    """product of DFA D with the last-j-cells window."""
    N = 1 << j
    idx = {(0, 0): 0}
    order = [(0, 0)]
    rows = []
    i = 0
    while i < len(order):
        s, w = order[i]
        row = []
        for b in (0, 1):
            key = (D[s][b], ((w << 1) | b) % N)
            if key not in idx:
                idx[key] = len(order)
                order.append(key)
            row.append(idx[key])
        rows.append(row)
        i += 1
    return rows


def attempt(machine, T=200000, every=97, j=0, orient="orig"):
    shapes = sample_shapes(machine, T, every, mirror=(orient == "mirror"))
    D = shapes_to_dfa(shapes)
    if j:
        D = product_ngram(D, j)
    m = machine if orient == "orig" else pds_complete.mirror(machine)
    st, info = pds_complete.complete(m, 1, D, 0, "L", max_trans=3_000_000)
    cert = None
    if st == "FOUND":
        cert = info if orient == "orig" else pds_complete.unmirror_cert(info, machine)
        ok, why = check_ctl.check(json.loads(json.dumps(cert)))
        if not ok:
            st, cert = "FOUND_BUT_INVALID:" + why, None
    return st, len(shapes), len(D), cert


if __name__ == "__main__":
    M = sys.argv[1]
    T = int(sys.argv[2]) if len(sys.argv) > 2 else 200000
    every = int(sys.argv[3]) if len(sys.argv) > 3 else 97
    j = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    for orient in ("orig", "mirror"):
        t = time.time()
        st, ns, nd, c = attempt(M, T, every, j, orient)
        print(orient, st, "shapes", ns, "|left|", nd, "%.1fs" % (time.time() - t))
