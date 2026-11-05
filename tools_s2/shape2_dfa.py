#!/usr/bin/env python3
"""
shape2_dfa.py -- nested-shape LEFT DFAs (k = 1), completed by pds_complete.  Untrusted search code.

Improves shape_dfa.py in two ways that matter on list-of-counters tapes such as
`(1001100)^n 1 (10)^9 [0 0 1 1 0 (01)^x]^m ...`:
  * level-1 runs w+ with period up to MAXP (default 10; shape_dfa stops at 4);
  * level-2 groups: a token sequence repeated >= 2 times becomes (seq)+, so a list with more
    elements than any sampled one is still recognised instead of falling into the sink class.
The left halves of sampled configurations are tokenized, the token trees are compiled into an
epsilon-NFA over cells (union over observed skeletons via a trie of top-level tokens), leading zeros
allowed, and determinized.  Words matching no skeleton fall into the empty-set class (the sink).
pds_complete then decides exactly whether ANY regular right side works for that left DFA, and every
certificate is re-checked by check_ctl.  "NO_CERT" is exact only for the DFA that was built.

    python3 shape2_dfa.py MACHINE [T] [every] [maxp] [levels]
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ctl_lib
import pds_complete
import check_ctl

MAX_STATES = 50000


def tok1(cells, maxp=10, minrep=2, mincells=3):
    out = []
    i, n = 0, len(cells)
    while i < n:
        best = None
        for p in range(1, maxp + 1):
            if i + 2 * p > n:
                break
            w = cells[i:i + p]
            e = 1
            while cells[i + e * p:i + (e + 1) * p] == w:
                e += 1
            if e >= minrep and e * p >= mincells and (best is None or e * p > best[0] * len(best[1])):
                best = (e, w)
        if best:
            out.append(("rep", tuple(best[1])))
            i += best[0] * len(best[1])
        else:
            out.append(("lit", cells[i]))
            i += 1
    return out


def tok2(toks, maxlen=8, minrep=2):
    """group repeated token sequences (length >= 2) into ('grp', seq)."""
    out = []
    i, n = 0, len(toks)
    while i < n:
        best = None
        for L in range(2, maxlen + 1):
            if i + 2 * L > n:
                break
            w = toks[i:i + L]
            e = 1
            while toks[i + e * L:i + (e + 1) * L] == w:
                e += 1
            if e >= minrep and (best is None or e * L > best[0] * len(best[1])):
                best = (e, w)
        if best:
            out.append(("grp", tuple(best[1])))
            i += best[0] * len(best[1])
        else:
            out.append(toks[i])
            i += 1
    return out


def shape_of(cells, maxp=10, levels=2):
    t = tok1(cells, maxp)
    for _ in range(levels - 1):
        t2 = tok2(t)
        if t2 == t:
            break
        t = t2
    return tuple(t)


def sample_shapes(machine, T=200000, every=97, mirror=False, maxp=10, levels=2):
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
            shapes.add(shape_of(cells, maxp, levels))
    return shapes


class NFA:
    def __init__(self):
        self.n = 1
        self.tr = {}     # (state, bit) -> set
        self.eps = {}    # state -> set

    def new(self):
        self.n += 1
        return self.n - 1

    def add(self, a, b, c):
        self.tr.setdefault((a, b), set()).add(c)

    def addeps(self, a, c):
        self.eps.setdefault(a, set()).add(c)

    def word(self, s, w, end):
        cur = s
        for b in w[:-1]:
            nx = self.new()
            self.add(cur, b, nx)
            cur = nx
        self.add(cur, w[-1], end)

    def token(self, s, tok, end):
        if tok[0] == "lit":
            self.add(s, tok[1], end)
        elif tok[0] == "rep":
            self.word(s, tok[1], end)
            self.word(end, tok[1], end)
        else:  # grp: seq+ ; s -seq-> end, end -seq-> end
            self.seq(s, tok[1], end)
            self.seq(end, tok[1], end)

    def seq(self, s, toks, end):
        cur = s
        for t in toks[:-1]:
            nx = self.new()
            self.token(cur, t, nx)
            cur = nx
        self.token(cur, toks[-1], end)


def shapes_to_dfa(shapes, max_states=None):
    max_states = max_states or MAX_STATES
    A = NFA()
    A.add(0, 0, 0)
    trie = {}
    for sh in shapes:
        node = 0
        for tok in sh:
            key = (node, tok)
            if key not in trie:
                nx = A.new()
                A.token(node, tok, nx)
                trie[key] = nx
            node = trie[key]

    def close(S):
        st = list(S)
        S = set(S)
        while st:
            x = st.pop()
            for y in A.eps.get(x, ()):
                if y not in S:
                    S.add(y)
                    st.append(y)
        return frozenset(S)
    start = close([0])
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
                U |= A.tr.get((s, b), set())
            U = close(U)
            if U not in idx:
                idx[U] = len(order)
                order.append(U)
                if len(order) > max_states:
                    raise MemoryError("shape2 dfa too big")
            row.append(idx[U])
        rows.append(row)
        i += 1
    sink = idx.get(frozenset())
    return rows, sink


def attempt(machine, T=200000, every=97, orient="orig", maxp=10, levels=2, j=0):
    shapes = sample_shapes(machine, T, every, orient == "mirror", maxp, levels)
    D, sink = shapes_to_dfa(shapes)
    if j:
        import shape_dfa
        D = shape_dfa.product_ngram(D, j)
        sink = None  # product: sink no longer a single state (diagnostic off)
    m = machine if orient == "orig" else pds_complete.mirror(machine)
    st, info = pds_complete.complete(m, 1, D, 0, "L", max_trans=3_000_000)
    cert, diag = None, {}
    if st == "FOUND":
        cert = info if orient == "orig" else pds_complete.unmirror_cert(info, machine)
        ok, why = check_ctl.check(json.loads(json.dumps(cert)))
        if not ok:
            st, cert = "FOUND_BUT_INVALID:" + why, None
    elif st == "NO_CERT":
        diag = {"sink_reached": sink is not None and sink in info["left_seen"],
                "halt_in_sink": sink is not None and info["halting_head"][0] == sink,
                "left_seen": len(info["left_seen"])}
    return st, len(shapes), len(D), cert, diag


if __name__ == "__main__":
    M = sys.argv[1]
    T = int(sys.argv[2]) if len(sys.argv) > 2 else 200000
    every = int(sys.argv[3]) if len(sys.argv) > 3 else 97
    maxp = int(sys.argv[4]) if len(sys.argv) > 4 else 10
    levels = int(sys.argv[5]) if len(sys.argv) > 5 else 2
    for orient in ("orig", "mirror"):
        t = time.time()
        try:
            st, ns, nd, c, dg = attempt(M, T, every, orient, maxp, levels)
            print(orient, st, "shapes", ns, "|left|", nd, dg, "%.1fs" % (time.time() - t))
        except MemoryError as ex:
            print(orient, "TOO_BIG", ex)
