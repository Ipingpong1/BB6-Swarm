#!/usr/bin/env python3
"""
tnf_sweep.py -- TNF partial-DFA macro CTL search over a machine list (both orientations, both start
sides for k > 1).  Variants "k:maxsize:maxT:nodes[:w]" (iterative deepening n = m = 1..maxsize) (w = also try WFAR-style weights on complete
bases).  Certificates (ctl-macro-v1 or wctl-macro-v1) are re-checked on the ORIGINAL machine.

    python3 tnf_sweep.py MACHINES OUT_PREFIX VARIANTS [--procs 3]
"""
import argparse, json, multiprocessing as mp, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tnf_search, pds_complete, check_ctl, check_wctl
from wsweep import unmirror_w
from sweep import load


def work(args):
    mid, mach, variants = args
    out = []
    for v in variants:
        k, size, T, nodes, w = v
        for orient in ("orig", "mirror"):
            m = mach if orient == "orig" else pds_complete.mirror(mach)
            t0 = time.time()
            cert, stats = None, {}
            for side in ((0, 1) if k > 1 else (0,)):
                cert, st = tnf_search.search_id(m, k, size, T, nodes, side, w)
                stats["side%d" % side] = st
                if cert:
                    break
            rec = {"id": mid, "machine": mach, "k": k, "maxsize": size, "maxT": T, "nodes_limit": nodes,
                   "weights": w, "orient": orient, "stats": stats, "secs": round(time.time() - t0, 2)}
            if cert:
                if orient == "mirror":
                    cert = (pds_complete.unmirror_cert(cert, mach) if cert["format"] == "ctl-macro-v1"
                            else unmirror_w(cert, mach))
                chk = check_ctl.check if cert["format"] == "ctl-macro-v1" else check_wctl.check
                ok, msg = chk(json.loads(json.dumps(cert)))
                rec["status"] = "FOUND" if ok else "FOUND_BUT_INVALID"
                rec["check_msg"] = msg
                if not ok:
                    cert = None
            else:
                rec["status"] = "NONE"
            out.append((rec, cert))
            if cert:
                return out
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("machines"); ap.add_argument("out"); ap.add_argument("variants")
    ap.add_argument("--procs", type=int, default=3)
    a = ap.parse_args()
    variants = []
    for v in a.variants.split(","):
        p = v.split(":")
        variants.append((int(p[0]), int(p[1]), int(p[2]), int(p[3]), len(p) > 4 and p[4] == "w"))
    jobs = [(mid, mach, variants) for mid, mach in load(a.machines)]
    found = 0; nerr = 0; t0 = time.time()
    with open(a.out + ".attempts.jsonl", "a") as fa, open(a.out + ".found.jsonl", "a") as ff, mp.Pool(a.procs) as pool:
        for i, res in enumerate(pool.imap_unordered(work, jobs)):
            for rec, cert in res:
                fa.write(json.dumps(rec) + "\n")
                nerr += str(rec.get("status", "")).startswith("ERROR") or "error" in str(rec.get("end", ""))
                if cert:
                    ff.write(json.dumps(cert) + "\n"); found += 1
            fa.flush(); ff.flush()
            if (i + 1) % 25 == 0:
                print("%d/%d machines, %d found, %.0fs" % (i + 1, len(jobs), found, time.time() - t0), flush=True)
    print("DONE %d machines, %d found, %d ERROR attempts, %.0fs" % (len(jobs), found, nerr, time.time() - t0))


if __name__ == "__main__":
    main()
