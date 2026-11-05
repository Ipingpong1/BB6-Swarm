#!/usr/bin/env python3
"""
wsweep.py -- weighted macro-CTL search (macro-block MITM-WFAR style) over a machine list.
Left/right DFAs = n-gram DFAs over k-blocks; weights: one left transition +1 and one right transition
+1 or -1 (MITM-WFAR's default search uses single +-1 transition pairs at cell level).
    python3 wsweep.py MACHINES OUT_PREFIX "k:jl:jr,..." [--procs 3]
"""
import argparse, json, multiprocessing as mp, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ctl_lib, wctl_lib, check_wctl, pds_complete
from sweep import load


def unmirror_w(c, machine):
    k = c["k"]; A = 1 << k
    rev = [int(format(a, "0%db" % k)[::-1], 2) for a in range(A)]
    swap = lambda D: [[row[rev[a]] for a in range(A)] for row in D]
    acc = sorted([e[4], e[1], 1 - e[2], rev[e[3]], e[0], e[5], e[6]] for e in c["accept"])
    st = dict(c["start"]); st["side"] = {"L": "R", "R": "L"}[st["side"]]
    return {"format": "wctl-macro-v1", "machine": machine, "k": k, "start": st,
            "left": swap(c["right"]), "right": swap(c["left"]),
            "wleft": swap(c["wright"]), "wright": swap(c["wleft"]), "accept": acc}


def work(args):
    mid, mach, variants = args
    out = []
    for (k, jl, jr) in variants:
        A = 1 << k
        L, R = pds_complete.ngram_dfa(k, jl), pds_complete.ngram_dfa(k, jr)
        for orient in ("orig", "mirror"):
            m = mach if orient == "orig" else pds_complete.mirror(mach)
            ns, de = ctl_lib.parse_machine(m)
            tab = ctl_lib.macro_table(de, ns, k)
            t0 = time.time(); tried = 0; found = None; reasons = {}
            for sl in range(len(L)):
                for al in range(A):
                    for sr in range(len(R)):
                        for ar in range(A):
                            for sign in (1, -1):
                                wl = [[0] * A for _ in L]; wr = [[0] * A for _ in R]
                                wl[sl][al] = 1; wr[sr][ar] = sign
                                for side in (("L", "R") if k > 1 else ("L",)):
                                    stt, W0 = wctl_lib.start_tw(de, k, L, R, wl, wr, 0, side)
                                    I, why = wctl_lib.wclosure(tab, k, L, R, wl, wr, stt, W0)
                                    tried += 1
                                    if I is not None:
                                        found = wctl_lib.make_wcert(m, k, L, R, wl, wr, I, 0, side)
                                        break
                                    reasons[why[0] if isinstance(why, tuple) else why] = reasons.get(why[0] if isinstance(why, tuple) else why, 0) + 1
                                if found: break
                            if found: break
                        if found: break
                    if found: break
                if found: break
            rec = {"id": mid, "machine": mach, "k": k, "jl": jl, "jr": jr, "orient": orient,
                   "tried": tried, "secs": round(time.time() - t0, 2), "fail_reasons": reasons}
            cert = None
            if found:
                cert = found if orient == "orig" else unmirror_w(found, mach)
                ok, msg = check_wctl.check(json.loads(json.dumps(cert)))
                rec["status"] = "FOUND" if ok else "FOUND_BUT_INVALID"
                rec["check_msg"] = msg
                if not ok: cert = None
            else:
                rec["status"] = "NONE"
            out.append((rec, cert))
            if cert: return out
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("machines"); ap.add_argument("out"); ap.add_argument("variants")
    ap.add_argument("--procs", type=int, default=3)
    a = ap.parse_args()
    variants = [tuple(int(x) for x in v.split(":")) for v in a.variants.split(",")]
    jobs = [(mid, mach, variants) for mid, mach in load(a.machines)]
    found = 0; nerr = 0; t0 = time.time()
    with open(a.out + ".attempts.jsonl", "a") as fa, open(a.out + ".found.jsonl", "a") as ff, mp.Pool(a.procs) as pool:
        for i, res in enumerate(pool.imap_unordered(work, jobs)):
            for rec, cert in res:
                fa.write(json.dumps(rec) + "\n")
                nerr += str(rec.get("status", "")).startswith("ERROR") or "error" in str(rec.get("end", ""))
                if cert: ff.write(json.dumps(cert) + "\n"); found += 1
            fa.flush(); ff.flush()
            if (i + 1) % 25 == 0:
                print("%d/%d machines, %d found, %.0fs" % (i + 1, len(jobs), found, time.time() - t0), flush=True)
    print("DONE %d machines, %d found, %d ERROR attempts, %.0fs" % (len(jobs), found, nerr, time.time() - t0))


if __name__ == "__main__":
    main()
