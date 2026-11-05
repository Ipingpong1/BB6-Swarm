#!/usr/bin/env python3
"""fool_export.py -- convert fool.c (ctl-fool-v1) / foolcut.c (ctl-fool-v2) output lines to\ncertificates (one JSON per line).
Only cliques of size >= MINN+1 are exported (N = clique size - 1).

    python3 fool_export.py FOOL_OUTPUT [MINN] > CERTS.jsonl
"""
import json
import sys


def parse(line, minn=1):
    t = line.split()
    if len(t) > 6 and t[2] == "side" and "vert" in t:
        return parse_cut(t, minn)
    if len(t) < 6 or t[2] != "side" or "times" not in t:
        return None
    side = t[3]
    n = int(t[t.index("n") + 1])
    if n - 1 < minn:
        return None
    times = [int(x) for x in t[t.index("times") + 1].split(",")]
    wit = []
    for w in t[t.index("wit") + 1:]:
        x, y, d, s = (int(v) for v in w.split(":"))
        wit.append([x, y, d, s])
    assert len(times) == n
    return {"format": "ctl-fool-v1", "id": t[0], "machine": t[1], "side": side, "times": times,
            "N": n - 1, "witnesses": wit}


def parse_cut(t, minn):
    """foolcut.c / foolext.c line -> ctl-fool-v2; foolextk.c line -> ctl-fool-v3."""
    n = int(t[t.index("n") + 1])
    if n - 1 < minn:
        return None
    verts = [[int(a) for a in v.split(":")] for v in t[t.index("vert") + 1].split(",")]
    wit = [[int(v) for v in w.split(":")] for w in t[t.index("wit") + 1:]]
    assert len(verts) == n
    c = {"format": "ctl-fool-v2", "id": t[0], "machine": t[1], "side": t[3], "vertices": verts,
         "N": n - 1, "witnesses": wit}
    if len(t) > 7 and t[4] == "k" and t[6] == "grid":      # foolextk.c: block version
        c.update(format="ctl-fool-v3", k=int(t[5]), grid=int(t[7]))
    return c


if __name__ == "__main__":
    minn = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    for line in open(sys.argv[1]):
        c = parse(line, minn)
        if c:
            print(json.dumps(c))
