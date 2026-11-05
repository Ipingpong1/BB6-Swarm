#!/usr/bin/env python3
"""
test_fool_vs_certs.py -- falsification test: fooling-set bounds vs KNOWN valid certificates.

For every ctl-macro-v1 certificate with k = 1 and start at step 0 in CERTS (re-checked by check_ctl),
compute fooling-set bounds for its machine with the search binaries (crossings: fool; cuts: foolcut,
foolext), keep those check_fool accepts, and verify N < number of reachable states of the
certificate's DFA on that side.  A violation would mean a bug in check_ctl, check_fool or the argument.

    python3 test_fool_vs_certs.py CERTS.jsonl FOOL FOOLCUT FOOLEXT
"""
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_ctl
import check_fool
import fool_export
from test_lb_consistency import reach


def main():
    certs = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
    fool, foolcut, foolext = sys.argv[2:5]
    size = {}
    for c in certs:
        if c.get("k") != 1 or (c.get("start") or {}).get("steps", 0) != 0:
            continue
        ok, why = check_ctl.check(json.loads(json.dumps(c)))
        if not ok:
            continue
        sz = (reach(c["left"]), reach(c["right"]))
        m = c["machine"]
        size[m] = min(size.get(m, sz), sz, key=lambda x: x[0] + x[1]) if m in size else sz
        if m in size:   # keep the smallest per side
            size[m] = (min(size[m][0], sz[0]), min(size[m][1], sz[1]))
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        for i, m in enumerate(sorted(size)):
            f.write("p%d %s\n" % (i, m))
        fn = f.name
    runs = [[fool, fn, "200", "120", "7", "3000", "0"], [fool, fn, "1000", "120", "37", "3000", "0"],
            [foolcut, fn, "200", "30", "11", "2000", "3"], [foolext, fn, "200", "120", "7", "3000", "3", "200", "2"]]
    nb = nrej = viol = tight = 0
    best = {}
    for cmd in runs:
        out = subprocess.run(cmd, capture_output=True, text=True).stdout
        for line in out.splitlines():
            c = fool_export.parse(line, 1)
            if not c:
                continue
            ok, why = check_fool.check(c)
            if not ok:
                nrej += 1
                print("rejected by check_fool:", c["machine"], why)
                continue
            nb += 1
            lim = size[c["machine"]][0 if c["side"] == "L" else 1]
            tight += c["N"] == lim - 1
            if c["N"] >= lim:
                viol += 1
                print("VIOLATION", c["machine"], c["side"], "N", c["N"], "certificate side size", lim)
            key = (c["machine"], c["side"])
            best[key] = max(best.get(key, 0), c["N"])
    os.unlink(fn)
    print("certified machines %d; valid bounds %d (rejected %d) on %d machine-sides; max N %d; "
          "bounds equal to certificate size - 1: %d; VIOLATIONS %d"
          % (len(size), nb, nrej, len(best), max(best.values(), default=0), tight, viol))


if __name__ == "__main__":
    main()
