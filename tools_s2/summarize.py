#!/usr/bin/env python3
"""summarize.py -- coverage table (markdown) from all analysis/s2/sweeps/*.attempts.jsonl logs.
A machine counts as decided by a variant only if a certificate for it is in a .found.jsonl file AND
passes the checker again here."""
import collections
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_ctl
import check_wctl

D = sys.argv[1] if len(sys.argv) > 1 else "analysis/s2/sweeps"


def variant_key(r, name):
    if "n" in r and "m" in r and "j" not in r:            # SAT sweep
        return "SAT k=%d n=%d m=%d side=%s%s" % (r["k"], r["n"], r["m"], r.get("side", "L"),
                                                 "" if r.get("normalized", True) else " (no d(0,0)=0 normalisation)")
    if r.get("family") in ("shape", "shape2") and "T" in r:   # shape_sweep
        return "%s-DFA k=1 T=%d every=%d j=%d maxstates=%d" % (r["family"], r["T"], r["every"], r["j"], r["maxstates"])
    if "family" in r:                                     # pds sweeps
        return "PDS %s k=%d j=%d" % (r["family"], r["k"], r["j"])
    if "jl" in r:                                         # weighted
        return "WFAR-macro ngram k=%d jl=%d jr=%d" % (r["k"], r["jl"], r["jr"])
    if "maxsize" in r:                                    # TNF
        return "TNF k=%d size<=%d nodes=%d%s" % (r["k"], r["maxsize"], r["nodes_limit"], " +w" if r.get("weights") else "")
    if "iters" in r:                                      # CEGAR
        return "CEGAR k=%d iters=%d" % (r["k"], r["iters"])
    return "?"


rows = collections.OrderedDict()
for f in sorted(glob.glob(os.path.join(D, "*.attempts.jsonl"))):
    name = os.path.basename(f).replace(".attempts.jsonl", "")
    per = collections.defaultdict(lambda: {"machines": set(), "status": collections.Counter(), "found": set()})
    for line in open(f):
        try:
            r = json.loads(line)
        except Exception:
            continue
        key = variant_key(r, name)
        per[key]["machines"].add(r["machine"])
        per[key]["status"][r.get("status", "?")] += 1
        if r.get("status") == "FOUND":
            per[key]["found"].add(r["machine"])
    found = set()
    ff = f.replace(".attempts.jsonl", ".found.jsonl")
    bad = 0
    if os.path.exists(ff):
        for line in open(ff):
            c = json.loads(line)
            chk = check_ctl.check if c["format"] == "ctl-macro-v1" else check_wctl.check
            ok, _ = chk(c)
            if ok:
                found.add(c["machine"])
            else:
                bad += 1
    rows[name] = (per, found, bad)

print("| sweep | variant | machines tried | attempt statuses | certified by this variant (certificate re-checked) |")
print("|---|---|---|---|---|")
for name, (per, found, bad) in rows.items():
    for key, v in per.items():
        st = ", ".join("%s %d" % (s, n) for s, n in sorted(v["status"].items()))
        print("| %s | %s | %d | %s | %d%s |" % (name, key, len(v["machines"]), st,
                                               len(found & v["found"]), " (%d invalid!)" % bad if bad else ""))
