#!/usr/bin/env python3
"""Holdout-derived halting machines for soundness tests: for holdout M and a transition tau that M
uses for the first time at step t (from the blank tape), the machine M[tau := halt] runs exactly as
M for t steps and then halts.  Output lines: "<id>:<tau> <machine> <t>" with t >= MIN."""
import sys
MIN = int(sys.argv[2]) if len(sys.argv) > 2 else 0
LIMIT = int(sys.argv[3]) if len(sys.argv) > 3 else 200000
for line in open(sys.argv[1]):
    mid, mach = line.split()[:2]
    g = mach.split("_")
    tr = {}
    for q in range(6):
        for b in range(2):
            t = g[q][3 * b:3 * b + 3]
            tr[q, b] = None if "-" in t else (int(t[0]), 1 if t[1] == "R" else -1, ord(t[2]) - 65)
    first = {}
    tape, pos, q = {}, 0, 0
    for step in range(LIMIT):
        b = tape.get(pos, 0)
        if (q, b) not in first:
            first[q, b] = step
            if len(first) == sum(1 for v in tr.values() if v is not None):
                break
        x = tr[q, b]
        if x is None:
            break  # (holdouts never halt)
        tape[pos] = x[0]; pos += x[1]; q = x[2]
    for (q, b), t in sorted(first.items(), key=lambda kv: kv[1]):
        if tr[q, b] is None or t < MIN or t == 0:
            continue
        gg = [list(s) for s in g]
        gg[q][3 * b:3 * b + 3] = list("---")
        print("%s:%s%d %s %d" % (mid, "ABCDEF"[q], b, "_".join("".join(s) for s in gg), t))
