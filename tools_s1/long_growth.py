#!/usr/bin/env python3
"""s1-triage: compare widths at 2^28 (features) with widths from a long macrosim run.
Usage: python3 long_growth.py analysis/clusters.json <macrosim outputs...> > analysis/long_runs.json
alpha_long = log(w_long / w_28) / log(t_long / t_28). width_cells from macrosim counts materialised blocks
(k-cell granularity), so it can exceed the visited width by < 2k cells.
"""
import json, sys, math, re
cl = json.load(open(sys.argv[1]))["machines"]
out = {}
for fn in sys.argv[2:]:
    for line in open(fn):
        m = re.match(r"(\S+) (\S+) k=(\d+) status=(\d) steps=(\d+) macro_steps=(\d+) width_cells=(\d+) lmat=(\d+) rmat=(\d+) runs=(\d+)", line)
        if not m:
            continue
        i, mach, k, st, steps, msteps, w, lm, rm, runs = m.groups()
        f = cl[mach]["features"]
        w28, t28 = f["width"], f["steps"]
        steps, w = int(steps), int(w)
        a = math.log(max(w, 1) / max(w28, 1)) / math.log(steps / t28) if steps > t28 else None
        out[mach] = {"id": i, "k": int(k), "status": int(st), "steps": steps, "macro_steps": int(msteps),
                     "width_cells": w, "left_cells": int(lm), "right_cells": int(rm), "runs": int(runs),
                     "alpha_short": f.get("alpha"), "alpha_long": round(a, 3) if a is not None else None,
                     "growth_bin": f.get("growth")}
json.dump(out, sys.stdout, indent=0)
