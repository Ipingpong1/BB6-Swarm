#!/usr/bin/env python3
"""s1-triage: compare widths at 2^28 (features) with widths from long macrosim runs.
Usage: python3 long_growth.py analysis/clusters.json <macrosim outputs...> > analysis/long_runs.json
Several runs (e.g. 2^34 and 2^36) can be given; per machine the points are sorted by step count.
alpha_long = log(w_max / w_28) / log(t_max / t_28) over [2^28, longest run];
alpha_late = exponent between the two longest runs (only when >= 2 long runs exist).
width_cells from macrosim counts materialised blocks (k-cell granularity), so it can exceed the visited width
by < 2k cells; alpha_late is therefore unreliable for machines of width < ~1000 cells.
"""
import json, sys, math, re
cl = json.load(open(sys.argv[1]))["machines"]
pts = {}
for fn in sys.argv[2:]:
    for line in open(fn):
        m = re.match(r"(\S+) (\S+) k=(\d+) status=(\d) steps=(\d+) macro_steps=(\d+) width_cells=(\d+) lmat=(\d+) rmat=(\d+) runs=(\d+)", line)
        if not m:
            continue
        i, mach, k, st, steps, msteps, w, lm, rm, runs = m.groups()
        pts.setdefault(mach, []).append({"id": i, "k": int(k), "status": int(st), "steps": int(steps), "macro_steps": int(msteps),
                                         "width_cells": int(w), "left_cells": int(lm), "right_cells": int(rm), "runs": int(runs)})
out = {}
for mach, P in pts.items():
    P.sort(key=lambda p: p["steps"])
    f = cl[mach]["features"]
    w28, t28 = f["width"], f["steps"]
    last = P[-1]
    a = (math.log(max(last["width_cells"], 1) / max(w28, 1)) / math.log(last["steps"] / t28)) if last["steps"] > t28 else None
    rec = dict(last)
    rec.update({"alpha_short": f.get("alpha"), "alpha_long": round(a, 3) if a is not None else None, "growth_bin": f.get("growth"),
                "points": [[p["steps"], p["width_cells"], p["status"]] for p in P]})
    if len(P) >= 2 and P[-1]["steps"] > P[-2]["steps"]:
        p0, p1 = P[-2], P[-1]
        rec["alpha_late"] = round(math.log(max(p1["width_cells"], 1) / max(p0["width_cells"], 1)) / math.log(p1["steps"] / p0["steps"]), 3)
    out[mach] = rec
json.dump(out, sys.stdout, indent=0)
