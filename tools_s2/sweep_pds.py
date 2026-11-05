#!/usr/bin/env python3
"""
sweep_pds.py -- pushdown completion of structured left DFAs over a machine list.

    python3 sweep_pds.py MACHINES OUT_PREFIX "k:j,k:j,..." [--procs 4] [--maxtrans N] [--family ngram]

For each machine and variant, tries the machine as given and mirrored (certificates for the mirror
are converted back and re-checked on the original machine).  Writes OUT_PREFIX.attempts.jsonl and
OUT_PREFIX.found.jsonl (only certificates that pass check_ctl).
"""
import argparse
import json
import multiprocessing as mp
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pds_complete
import check_ctl
from sweep import load

FAMILIES = {}


def fam_ngram(k, j):
    return pds_complete.ngram_dfa(k, j)


FAMILIES["ngram"] = fam_ngram
FAMILIES["runs3"] = lambda k, j: pds_complete.runs_dfa(k, j, 3)
FAMILIES["runs5"] = lambda k, j: pds_complete.runs_dfa(k, j, 5)
FAMILIES["ngflag1"] = lambda k, j: pds_complete.ngram_flag_dfa(k, j, 1)
FAMILIES["ngflag3"] = lambda k, j: pds_complete.ngram_flag_dfa(k, j, 3)
FAMILIES["runsmod2"] = lambda k, j: pds_complete.runsmod_dfa(k, j, 2, 2)
for _nr in (1, 2):
    for _c in (2, 4):
        for _p in (1, 2, 3, 4, 6):
            FAMILIES["outer%dc%dp%d" % (_nr, _c, _p)] = (lambda nr, c, p: lambda k, j:
                                                       pds_complete.outer_runs_dfa(k, nr, c, p, j))(_nr, _c, _p)


def work(args):
    mid, mach, variants, maxtrans, family, T0 = args
    out = []
    for (k, j) in variants:
        for orient in ("orig", "mirror"):
            m = mach if orient == "orig" else pds_complete.mirror(mach)
            t = time.time()
            try:
                left = FAMILIES[family](k, j)
                for side in ("L", "R") if k > 1 else ("L",):
                    st, info = pds_complete.complete(m, k, left, T0, side, max_trans=maxtrans)
                    if st == "FOUND":
                        break
            except MemoryError:
                st, info = "MEMORY", None
            rec = {"id": mid, "machine": mach, "k": k, "j": j, "family": family, "orient": orient, "start_steps": T0,
                   "status": st, "secs": round(time.time() - t, 3)}
            if st == "NO_CERT":
                rec["halting_head"] = info["halting_head"]
            cert = None
            if st == "FOUND":
                cert = info if orient == "orig" else pds_complete.unmirror_cert(info, mach)
                ok, why = check_ctl.check(json.loads(json.dumps(cert)))
                rec["checked"] = ok
                rec["check_msg"] = why
                if not ok:
                    cert = None
            out.append((rec, cert))
            if cert is not None:
                return out
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("machines")
    ap.add_argument("out")
    ap.add_argument("variants")
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--maxtrans", type=int, default=2_000_000)
    ap.add_argument("--family", default="ngram")
    ap.add_argument("--start", type=int, default=0, help="certificate starts after this many TM steps")
    a = ap.parse_args()
    variants = [tuple(int(x) for x in v.split(":")) for v in a.variants.split(",")]
    ms = load(a.machines)
    jobs = [(mid, mach, variants, a.maxtrans, a.family, a.start) for mid, mach in ms]
    found = 0; nerr = 0
    t0 = time.time()
    with open(a.out + ".attempts.jsonl", "a") as fa, open(a.out + ".found.jsonl", "a") as ff, \
            mp.Pool(a.procs) as pool:
        for i, res in enumerate(pool.imap_unordered(work, jobs)):
            for rec, cert in res:
                fa.write(json.dumps(rec) + "\n")
                nerr += str(rec.get("status", "")).startswith("ERROR") or "error" in str(rec.get("end", ""))
                if cert is not None:
                    ff.write(json.dumps(cert) + "\n")
                    found += 1
            fa.flush(); ff.flush()
            if (i + 1) % 50 == 0:
                print("%d/%d machines, %d found, %.0fs" % (i + 1, len(jobs), found, time.time() - t0), flush=True)
    print("DONE %d machines, %d found, %d ERROR attempts, %.0fs" % (len(jobs), found, nerr, time.time() - t0))


if __name__ == "__main__":
    main()
