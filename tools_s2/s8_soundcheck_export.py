#!/usr/bin/env python3
"""Export every attempt on the s8 strong set as '<machine> NONHALT|UNKNOWN <method>' (NONHALT iff a
checker-verified certificate exists in the corresponding .found.jsonl) for tools_s8/soundcheck_strong.py."""
import glob, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_ctl, check_wctl
D = "analysis/s2/sweeps"
lines = {}
for f in sorted(glob.glob(D + "/s8*.attempts.jsonl")):
    name = os.path.basename(f).split(".")[0]
    for l in open(f):
        r = json.loads(l)
        lines.setdefault(r["machine"], set())
    ff = f.replace(".attempts.jsonl", ".found.jsonl")
    if os.path.exists(ff):
        for l in open(ff):
            c = json.loads(l)
            chk = check_ctl.check if c["format"] == "ctl-macro-v1" else check_wctl.check
            if chk(c)[0]:
                lines[c["machine"]].add(name)
out = sys.argv[1]
with open(out, "w") as fo:
    for m, s in sorted(lines.items()):
        fo.write("%s %s %s\n" % (m, "NONHALT" if s else "UNKNOWN", ",".join(sorted(s)) or "-"))
print(len(lines), "machines exported,", sum(1 for s in lines.values() if s), "NONHALT")
