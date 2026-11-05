#!/usr/bin/env python3
"""
sweep.py -- run the macro-CTL SAT search over a machine list for a list of variants.

    python3 sweep.py MACHINES_FILE OUT_PREFIX VARIANTS [--procs 4] [--budget 100000] [--skip FILE]

MACHINES_FILE: lines "<id> <machine> ..." or "<machine> ..." (machine = first token in standard text format)
VARIANTS: comma list of k:n:m[:side], e.g. "2:3:3,3:2:2:R"
Writes OUT_PREFIX.attempts.jsonl (every attempt) and OUT_PREFIX.found.jsonl (verified certificates).
A machine is skipped for later variants once one variant certifies it.
"""
import argparse
import re
import json
import multiprocessing as mp
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import find_ctl_sat
import check_ctl


MACHINE_RE = re.compile(r"^([01-][LR-][A-Z-]){2}(_([01-][LR-][A-Z-]){2})+$")


def load(path):
    """lines "<id> <machine> ..." or "<machine> ...": the machine is the first token that matches the
    standard text format (ids may contain '_', so do not guess by '_')."""
    out = []
    for line in open(path):
        toks = line.split()
        if not toks or toks[0].startswith("#"):
            continue
        ms = [i for i, t in enumerate(toks) if MACHINE_RE.match(t)]
        if not ms:
            raise ValueError("no machine on line: %r" % line)
        i = ms[0]
        out.append((toks[0] if i > 0 else toks[i], toks[i]))
    return out


def work(args):
    mid, mach, variants, budget, normalize = args
    res = []
    for (k, n, m, side) in variants:
        t = time.time()
        try:
            st, cert = find_ctl_sat.search(mach, k, n, m, budget, side, normalize=normalize)
        except Exception as ex:
            st, cert = "ERROR:%r" % (ex,), None
        rec = {"id": mid, "machine": mach, "k": k, "n": n, "m": m, "side": "LR"[side],
               "status": st, "secs": round(time.time() - t, 2), "normalized": normalize}
        if cert is not None and st == "FOUND":
            ok, why = check_ctl.check(json.loads(json.dumps(cert)))
            rec["checked"] = ok
            rec["check_msg"] = why
            res.append((rec, cert))
            break
        res.append((rec, None))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("machines")
    ap.add_argument("out")
    ap.add_argument("variants")
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--budget", type=int, default=100000)
    ap.add_argument("--no-normalize", action="store_true", help="do not assume d(0,0)=0 on the DFAs")
    ap.add_argument("--skip", default=None, help="file with machine texts to skip (already decided)")
    a = ap.parse_args()
    variants = []
    for v in a.variants.split(","):
        p = v.split(":")
        side = 1 if len(p) > 3 and p[3] == "R" else 0
        variants.append((int(p[0]), int(p[1]), int(p[2]), side))
    ms = load(a.machines)
    skip = set()
    if a.skip and os.path.exists(a.skip):
        for line in open(a.skip):
            try:
                skip.add(json.loads(line)["machine"])
            except Exception:
                pass
    ms = [x for x in ms if x[1] not in skip]
    jobs = [(mid, mach, variants, a.budget, not a.no_normalize) for mid, mach in ms]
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
            fa.flush()
            ff.flush()
            if (i + 1) % 25 == 0:
                print("%d/%d machines, %d found, %.0fs" % (i + 1, len(jobs), found, time.time() - t0), flush=True)
    print("DONE %d machines, %d found, %d ERROR attempts, %.0fs" % (len(jobs), found, nerr, time.time() - t0))


if __name__ == "__main__":
    main()
