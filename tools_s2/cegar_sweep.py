#!/usr/bin/env python3
"""cegar_sweep.py MACHINES OUT_PREFIX k iters [--procs N] -- budgeted CEGAR over a machine list,
both orientations; certificates re-checked on the ORIGINAL machine with check_ctl."""
import argparse, json, multiprocessing as mp, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cegar, pds_complete, check_ctl
from sweep import load

def work(args):
    mid, mach, k, iters, fb, only = args
    out = []
    for orient in ("orig", "mirror"):
        if only and orient not in only:
            continue
        m = mach if orient == "orig" else pds_complete.mirror(mach)
        t = time.time()
        try:
            c, hist = cegar.cegar(m, k, iters, doomed_fallback=fb)
        except Exception as ex:
            c, hist = None, [("error", repr(ex))]
        rec = {"id": mid, "machine": mach, "k": k, "orient": orient, "iters": iters, "secs": round(time.time() - t, 1),
               "final_left_size": [h[0] for h in hist if isinstance(h[0], int)][-1:] , "end": str(hist[-1])}
        if c is not None:
            if orient == "mirror":
                c = pds_complete.unmirror_cert(c, mach)
            ok, why = check_ctl.check(json.loads(json.dumps(c)))
            rec["status"] = "FOUND" if ok else "FOUND_BUT_INVALID"; rec["check_msg"] = why
            if not ok: c = None
        else:
            rec["status"] = "NONE"
        out.append((rec, c))
        if c: break
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("machines"); ap.add_argument("out")
    ap.add_argument("k", type=int); ap.add_argument("iters", type=int); ap.add_argument("--procs", type=int, default=1)
    ap.add_argument("--doomed-fallback", action="store_true")
    ap.add_argument("--only", default=None, help="file: lines <machine> <orient> to restrict orientations")
    a = ap.parse_args()
    only = {}
    if a.only:
        for l in open(a.only):
            mm, o = l.split()
            only.setdefault(mm, set()).add(o)
    jobs = [(mid, m, a.k, a.iters, a.doomed_fallback, only.get(m) if a.only else None)
            for mid, m in load(a.machines) if not a.only or m in only]
    found = 0; nerr = 0; t0 = time.time()
    with open(a.out + ".attempts.jsonl", "a") as fa, open(a.out + ".found.jsonl", "a") as ff, mp.Pool(a.procs) as pool:
        for i, res in enumerate(pool.imap_unordered(work, jobs)):
            for rec, c in res:
                fa.write(json.dumps(rec) + "\n")
                nerr += str(rec.get("status", "")).startswith("ERROR") or "error" in str(rec.get("end", ""))
                if c: ff.write(json.dumps(c) + "\n"); found += 1
            fa.flush(); ff.flush()
            if (i + 1) % 25 == 0: print("%d/%d machines, %d found, %.0fs" % (i + 1, len(jobs), found, time.time() - t0), flush=True)
    print("DONE %d machines, %d found, %d ERROR attempts, %.0fs" % (len(jobs), found, nerr, time.time() - t0))
