#!/usr/bin/env python3
"""
enum_left.py -- EXHAUSTIVE left DFAs + exact pushdown completion (k = 1).

For every initially connected DFA over {0, 1} with at most NMAX states (canonical BFS numbering, so
each DFA up to isomorphism appears once) run pds_complete.complete (exact for a fixed left DFA: it
decides whether ANY right side gives a ctl-macro-v1 certificate with that left DFA, start at step 0)
on the machine and on its mirror (= every RIGHT DFA with at most NMAX states, any left side).
If every attempt of an orientation ends NO_CERT, the statement is a complete negative:
    no ctl-macro-v1 certificate with k = 1, start at step 0, whose left (orig) resp. right (mirror)
    DFA has <= NMAX reachable states, whatever the other DFA is.
Any other status (RIGHT_TOO_BIG, TOO_BIG, ...) makes that orientation incomplete and is reported.
Certificates (if any) are re-checked with check_ctl before being written.

    python3 enum_left.py MACHINES OUT_PREFIX NMAX [--nmin N] [--procs 3] [--skip FILE]
--skip FILE: lines "id side" (side L = orig, R = mirror) to skip (e.g. already excluded by a valid
lower-bound certificate of N >= NMAX; the skip reason is recorded).
"""
import argparse
import json
import multiprocessing as mp
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_ctl
import pds_complete
from sweep import load


def canonical_dfas(n):
    """all initially connected DFAs with exactly n states over {0,1}, canonical BFS numbering."""
    out = []
    slots = [(s, a) for s in range(n) for a in range(2)]
    tab = [[0, 0] for _ in range(n)]

    def rec(i, used):
        if i == len(slots):
            if used == n:
                out.append([row[:] for row in tab])
            return
        s, a = slots[i]
        if s >= used:          # state s not reached yet: not canonical / not connected
            return
        # remaining slots must be able to introduce the missing states
        for t in range(min(used + 1, n)):
            tab[s][a] = t
            rec(i + 1, max(used, t + 1))
    rec(0, 1)
    return out


def work(args):
    mid, mach, dfas, skip = args
    res = {"id": mid, "machine": mach}
    found = None
    for orient in ("orig", "mirror"):
        side = "L" if orient == "orig" else "R"
        if side in skip:
            res[orient] = {"skipped": skip[side]}
            continue
        m = mach if orient == "orig" else pds_complete.mirror(mach)
        t0 = time.time()
        counts = {}
        for left in dfas:
            st, info = pds_complete.complete(m, 1, left, 0, "L", max_trans=2_000_000)
            counts[st] = counts.get(st, 0) + 1
            if st == "FOUND":
                cert = info if orient == "orig" else pds_complete.unmirror_cert(info, mach)
                ok, why = check_ctl.check(json.loads(json.dumps(cert)))
                if ok:
                    found = cert
                    counts["FOUND_CHECKED"] = counts.get("FOUND_CHECKED", 0) + 1
                    break
                counts["FOUND_BUT_INVALID"] = counts.get("FOUND_BUT_INVALID", 0) + 1
        res[orient] = {"counts": counts, "secs": round(time.time() - t0, 2),
                       "complete_negative": set(counts) == {"NO_CERT"}}
        if found:
            break
    return res, found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("machines")
    ap.add_argument("out")
    ap.add_argument("nmax", type=int)
    ap.add_argument("--procs", type=int, default=3)
    ap.add_argument("--skip")
    ap.add_argument("--nmin", type=int, default=1, help="only DFAs with nmin..nmax states (smaller sizes done elsewhere)")
    a = ap.parse_args()
    dfas = []
    for n in range(a.nmin, a.nmax + 1):
        dfas += canonical_dfas(n)
    print("DFAs with %d..%d states: %d" % (a.nmin, a.nmax, len(dfas)), flush=True)
    skips = {}
    if a.skip:
        for line in open(a.skip):
            if line.strip():
                i, sd, why = line.split(None, 2)
                skips.setdefault(i, {})[sd] = why.strip()
    ms = load(a.machines)
    jobs = [(mid, mach, dfas, skips.get(mid, {})) for mid, mach in ms]
    t0 = time.time()
    nf = 0
    with open(a.out + ".attempts.jsonl", "a") as fa, open(a.out + ".found.jsonl", "a") as ff, \
            mp.Pool(a.procs) as pool:
        for i, (res, cert) in enumerate(pool.imap_unordered(work, jobs)):
            res["nmax"] = a.nmax
            res["nmin"] = a.nmin
            fa.write(json.dumps(res) + "\n")
            fa.flush()
            if cert:
                ff.write(json.dumps(cert) + "\n")
                ff.flush()
                nf += 1
            if (i + 1) % 25 == 0:
                print("%d/%d machines, %d found, %.0fs" % (i + 1, len(jobs), nf, time.time() - t0), flush=True)
    print("DONE %d machines, %d found, %.0fs" % (len(jobs), nf, time.time() - t0))


if __name__ == "__main__":
    main()
