#!/usr/bin/env python3
"""lb_export.py -- convert lbpump output lines to ctl-lb-v1 certificates (jsonl on stdout).
    python3 lb_export.py LBPUMP_OUTPUT [minN]"""
import json
import sys


def parse(line):
    t = line.split()
    if "base-run-ended" in t or "no-crossing" in t:
        return []
    mid, mach = t[0], t[1]
    T0 = int(t[t.index("T0") + 1])
    k = int(t[t.index("k") + 1]) if "k" in t[:t.index("|")] else 1
    grid = int(t[t.index("grid") + 1]) if "grid" in t[:t.index("|")] else 0
    out = []
    bars = [i for i, x in enumerate(t) if x == "|"]
    for bi, side in zip(bars, ("L", "R")):
        N = int(t[bi + 2])
        if N == 0:
            continue
        seg = t[bi + 3:]
        rs = int(seg[seg.index("run_start") + 1])
        w = seg[seg.index("w") + 1]
        e = int(seg[seg.index("e") + 1])
        wits = []
        for tok in seg[seg.index("wit") + 1:]:
            if tok == "|":
                break
            sg = "+" if "+" in tok else "-"
            d, rest = tok.split(sg)
            steps, mult = rest.split("*") if "*" in rest else (rest, "1")
            wits.append([int(d), sg, int(steps), int(mult)])
        out.append({"format": "ctl-lb-v1", "id": mid, "machine": mach, "T0": T0, "k": k, "grid": grid, "side": side,
                    "run_start": rs, "w": w, "e": e, "N": N, "witnesses": wits})
    return out


if __name__ == "__main__":
    minN = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    for line in open(sys.argv[1]):
        for c in parse(line):
            if c["N"] >= minN:
                print(json.dumps(c))
