#!/usr/bin/env python3
"""
shape_sweep.py -- run the shape-DFA search (shape_dfa.attempt) over a machine list.

    python3 shape_sweep.py MACHINES_FILE OUT_PREFIX VARIANTS [--procs 4] [--secs 120]

VARIANTS: comma list of T:every:j[:maxstates], e.g. "200000:97:0,200000:97:3".
Both orientations are tried for every variant.  Writes OUT_PREFIX.attempts.jsonl and
OUT_PREFIX.found.jsonl; every certificate is re-checked with check_ctl.check before it is written.
The shape DFA is a heuristic guess; only NO_CERT for that DFA is exact (pds_complete), and the DFA
depends on the sampled run, so "none" here is not a complete negative for any family.
"""
import argparse
import json
import multiprocessing as mp
import os
import signal
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shape_dfa
import shape2_dfa
import check_ctl
from sweep import load


class Timeout(Exception):
    pass


def _alarm(sig, frm):
    raise Timeout()


def work(args):
    mid, mach, variants, secs, nested = args
    signal.signal(signal.SIGALRM, _alarm)
    out = []
    for (T, every, j, maxst) in variants:
        for orient in ("orig", "mirror"):
            t = time.time()
            rec = {"id": mid, "machine": mach, "family": "shape2" if nested else "shape", "k": 1, "T": T,
                   "every": every, "j": j, "maxstates": maxst, "orient": orient}
            cert = None
            signal.alarm(secs)
            try:
                if nested:
                    shape2_dfa.MAX_STATES = maxst
                    st, ns, nd, cert, diag = shape2_dfa.attempt(mach, T, every, orient, 10, 2, j)
                    rec.update(status=st, shapes=ns, left_states=nd, diag=diag)
                else:
                    shape_dfa.MAX_STATES = maxst
                    st, ns, nd, cert = shape_dfa.attempt(mach, T, every, j, orient)
                    rec.update(status=st, shapes=ns, left_states=nd)
            except Timeout:
                rec["status"] = "TIMEOUT"
            except MemoryError as ex:
                rec["status"] = "TOO_BIG:%s" % ex
            except Exception as ex:
                rec["status"] = "ERROR:%r" % (ex,)
            finally:
                signal.alarm(0)
            rec["secs"] = round(time.time() - t, 2)
            if cert is not None:
                ok, why = check_ctl.check(json.loads(json.dumps(cert)))
                rec["checked"] = ok
                rec["check_msg"] = why
                if not ok:
                    rec["status"] = "FOUND_BUT_INVALID"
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
    ap.add_argument("--secs", type=int, default=120)
    ap.add_argument("--nested", action="store_true", help="nested shapes (shape2_dfa: periods <= 10, groups)")
    a = ap.parse_args()
    variants = []
    for v in a.variants.split(","):
        p = [int(x) for x in v.split(":")]
        variants.append((p[0], p[1], p[2], p[3] if len(p) > 3 else 20000))
    ms = load(a.machines)
    jobs = [(mid, mach, variants, a.secs, a.nested) for mid, mach in ms]
    found = nerr = 0
    t0 = time.time()
    with open(a.out + ".attempts.jsonl", "a") as fa, open(a.out + ".found.jsonl", "a") as ff, \
            mp.Pool(a.procs) as pool:
        for i, res in enumerate(pool.imap_unordered(work, jobs)):
            for rec, cert in res:
                fa.write(json.dumps(rec) + "\n")
                nerr += str(rec["status"]).startswith(("ERROR", "FOUND_BUT"))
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
