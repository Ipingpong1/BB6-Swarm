#!/usr/bin/env python3
"""
sim_member.py -- semantic sanity check of a ctl-macro-v1 certificate: simulate the actual TM
(cell level, absolute block grid fixed by the start alignment) for T steps and test every
configuration at a macro boundary (the head just entered a new block) for membership in L.
For a VALID certificate every such configuration must be in L; for a halting machine the halting
configuration's macro word would have to be in L, so a VALID certificate is impossible.

The word extent follows check_ctl's word semantics: it starts as the START word and grows by one
block exactly when the head steps outside it.

    python3 sim_member.py CERT.json [T]
"""
import json
import sys


def run(cert, T=100000):
    groups = cert["machine"].split("_")
    tr = {}
    for q, g in enumerate(groups):
        for b in (0, 1):
            t = g[3 * b:3 * b + 3]
            ok = "-" not in t and 0 <= ord(t[2]) - 65 < len(groups)
            tr[q, b] = (int(t[0]), 1 if t[1] == "R" else -1, ord(t[2]) - 65) if ok else None
    k = cert["k"]
    acc = set(tuple(e) for e in cert["accept"])
    left, right = cert["left"], cert["right"]
    st = cert.get("start", {"steps": 0, "side": "L"})
    tape, pos, q = {}, 0, 0
    t = 0
    for _ in range(st["steps"]):
        x = tr[q, tape.get(pos, 0)]
        if x is None:
            return "halted in prefix"
        tape[pos] = x[0]; pos += x[1]; q = x[2]; t += 1
    base = pos if st["side"] == "L" else pos - k + 1   # absolute start of block 0
    blkof = lambda p: (p - base) // k
    ones = [p for p in tape if tape[p]]
    lo = min([blkof(p) for p in ones] + [0])
    hi = max([blkof(p) for p in ones] + [0])
    letter = lambda i: sum(tape.get(base + i * k + j, 0) << (k - 1 - j) for j in range(k))

    def member(side):
        hb = blkof(pos)
        s = 0
        for i in range(lo, hb):
            s = left[s][letter(i)]
        r = 0
        for i in range(hi, hb, -1):
            r = right[r][letter(i)]
        return (s, q, side, letter(hb), r) in acc

    checked = 0
    if not member(0 if st["side"] == "L" else 1):
        return "start config not in L"
    while t < T:
        x = tr[q, tape.get(pos, 0)]
        if x is None:
            return "HALTED at step %d (a VALID certificate is impossible!)" % t
        ob = blkof(pos)
        tape[pos] = x[0]; pos += x[1]; q = x[2]; t += 1
        nb = blkof(pos)
        if nb != ob:
            lo, hi = min(lo, nb), max(hi, nb)
            side = 0 if nb > ob else 1
            checked += 1
            if not member(side):
                return "config at step %d (macro boundary #%d) NOT in L" % (t, checked)
    return "ok: %d macro configs checked in %d steps" % (checked, T)


if __name__ == "__main__":
    c = json.load(open(sys.argv[1]))
    print(run(c, int(sys.argv[2]) if len(sys.argv) > 2 else 100000))
