#!/usr/bin/env python3
"""
lb_summary.py -- best rigorous lower bound per (machine, side) over impossibility certificate files.

Every certificate is RE-CHECKED here (check_lb for ctl-lb-v1, check_fool for ctl-fool-v1/v2/v3);
only VALID ones count.  Block-size certificates (ctl-lb-v1 / ctl-fool-v3 with k > 1) are about
ctl-macro-v1 with that k and grid; they are reported separately (min over all k grid offsets).

    python3 lb_summary.py OUT.md CERTS1.jsonl [CERTS2.jsonl ...]
Writes a markdown table (distribution + best list) to OUT.md and the best certificate per
machine-side (k = 1 statements only) to OUT.jsonl.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_fool
import check_lb


def main():
    out = sys.argv[1]
    best = {}
    blockbest = {}
    stats = {"valid": 0, "invalid": 0, "skipped_k>1": 0}
    for fn in sys.argv[2:]:
        for line in open(fn):
            if not line.strip():
                continue
            c = json.loads(line)
            fmt = c.get("format")
            if fmt == "ctl-lb-v1":
                ok, why = check_lb.check(c)
            elif fmt in ("ctl-fool-v1", "ctl-fool-v2", "ctl-fool-v3"):
                ok, why = check_fool.check(c)
            else:
                continue
            if not ok:
                stats["invalid"] += 1
                print("INVALID", fn, c["machine"], c.get("side"), why)
                continue
            stats["valid"] += 1
            kk = int(c.get("k", 1))
            if kk > 1:      # block statements: per (machine, side, k, grid)
                stats["skipped_k>1"] += 1
                key = (c["machine"], c["side"], kk, int(c.get("grid", 0)))
                blockbest[key] = max(blockbest.get(key, 0), int(c["N"]))
                continue
            key = (c["machine"], c["side"])
            if key not in best or c["N"] > best[key][0]["N"]:
                best[key] = (c, fmt, os.path.basename(fn))
    ids = {}
    for line in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "holdout.txt")):
        if line.strip():
            i, m = line.split()
            ids[m] = i
    lines = ["# Best rigorous lower bounds per holdout and side (k = 1 statements)", "",
             "Statement for an entry (machine, side, N): no closed language containing the reachable "
             "configuration named in the certificate (every certificate whose start is at or before that "
             "step) recognised with a %s automaton (DFA or NFA) of <= N states on that side, whatever the "
             "other side is; covers ctl-macro-v1 with k = 1 and MITM-DFA-style certificates (scanned cell "
             "part of the rest).  Re-checked: %d valid certificates, %d invalid, %d block-size (k > 1) "
             "certificates reported separately below." % ("left (right)", stats["valid"], stats["invalid"],
                                              stats["skipped_k>1"]), ""]
    for side in ("L", "R"):
        vals = [v[0]["N"] for (m, s), v in best.items() if s == side]
        hist = {}
        for n in vals:
            b = n if n < 10 else (10 if n < 15 else (15 if n < 20 else (20 if n < 30 else 30)))
            hist[b] = hist.get(b, 0) + 1
        lab = lambda b: str(b) if b < 10 else {10: "10-14", 15: "15-19", 20: "20-29", 30: ">=30"}[b]
        lines.append("Side %s: %d machines with a bound; distribution of N: %s" % (
            side, len(vals), ", ".join("%s: %d" % (lab(b), hist[b]) for b in sorted(hist))))
    per_m = {}
    for (m, s), v in best.items():
        per_m.setdefault(m, {})[s] = v
    both = sorted(per_m, key=lambda m: -max(v[0]["N"] for v in per_m[m].values()))
    lines += ["", "Machines with max(L, R) >= 10:", "", "| id | machine | N left | N right | from |",
              "|---|---|---|---|---|"]
    for m in both:
        d = per_m[m]
        mx = max(v[0]["N"] for v in d.values())
        if mx < 10:
            break
        f = lambda s: str(d[s][0]["N"]) if s in d else "-"
        src = ", ".join(sorted(set(v[1] for v in d.values())))
        lines.append("| %s | `%s` | %s | %s | %s |" % (ids.get(m, "?"), m, f("L"), f("R"), src))
    # block statements: a bound for ALL ctl-macro-v1 certificates with block size k needs every grid
    ks = sorted(set(k for (_, _, k, _) in blockbest))
    if ks:
        lines += ["", "## Block versions (ctl-macro-v1 with block size k; min over all k grid offsets)", ""]
    for k in ks:
        for side in ("L", "R"):
            ms = set(m for (m, sd, kk, _) in blockbest if kk == k and sd == side)
            vals = []
            for m in ms:
                gs = [blockbest.get((m, side, k, g), 0) for g in range(k)]
                if min(gs) > 0:
                    vals.append(min(gs))
            hist = {}
            for n in vals:
                hist[n] = hist.get(n, 0) + 1
            lines.append("k = %d, side %s: %d machines with a bound for every grid; distribution of N: %s; max %d" % (
                k, side, len(vals), ", ".join("%d: %d" % (b, hist[b]) for b in sorted(hist)), max(vals, default=0)))
    open(out, "w").write("\n".join(lines) + "\n")
    with open((out[:-3] if out.endswith(".md") else out) + ".jsonl", "w") as f:
        for (m, s), v in sorted(best.items()):
            f.write(json.dumps(v[0]) + "\n")
    print("\n".join(lines[:12]))


if __name__ == "__main__":
    main()
