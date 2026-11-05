#!/usr/bin/env python3
"""
lazy_left.py -- LAZY (TNF-style) enumeration of left DFAs with exact pushdown completion (k = 1).

Same question as enum_left.py (does ANY ctl-macro-v1 certificate with k = 1, start at step 0, exist
whose left DFA has <= NMAX states, with any right side?), but the left DFA is built lazily:
transitions start undefined; the pushdown saturation of pds_complete (copied here, unchanged except
for partial DFAs) uses only defined transitions and DEFERS every R-exit that needs an undefined
transition dL(s, a).  Monotonicity: defining more transitions only adds runs of the abstract pushdown
system (R-exits get a target, L-exits get more predecessors (s0, y) with dL(s0, y) = s, more states
become reachable).  Hence
  * if the saturation with the partial DFA reaches a HALT head, EVERY completion reaches it: all
    DFAs extending the partial one are excluded at once;
  * otherwise branch on one deferred (or, if none, on any undefined transition of a reachable state):
    its target is an existing state or the next new state (canonical numbering, so every DFA up to
    isomorphism is reached at most once);
  * a complete DFA without HALT is handed to pds_complete.complete (the original code), whose
    certificate is re-checked with check_ctl.
The search is exhaustive over all DFAs with <= NMAX states (incomplete only if a node limit or the
saturation size limit is hit, which is reported).

    python3 lazy_left.py MACHINES OUT_PREFIX NMAX [--procs 3] [--nodes 2000000]
"""
import argparse
import json
import multiprocessing as mp
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_ctl
import ctl_lib
import pds_complete
from sweep import load


def saturate(nst, delta, tab, left, max_trans=2_000_000):
    """pds_complete.complete's saturation for k = 1, start 0, side L, with a PARTIAL left DFA
    (left[s][a] is None if undefined).  Returns ("HALT", None) | ("DEFER", (s, a)) | ("OK", None) |
    ("TOO_BIG", None)."""
    k, A = 1, 2
    BOT = A
    n = len(left)
    # states reachable via defined transitions
    RL, st = {0}, [0]
    while st:
        s = st.pop()
        for t in left[s]:
            if t is not None and t not in RL:
                RL.add(t)
                st.append(t)
    pred = [[] for _ in range(n)]
    for s0 in RL:
        for y in range(A):
            t = left[s0][y]
            if t is not None:
                pred[t].append((s0, y))
    NP = n * nst * 2

    def P(s, q, sd):
        return (s * nst + q) * 2 + sd

    word = [0, BOT]          # start at step 0: blank tape, head block 0, right side empty
    p0 = P(0, 0, 0)
    nxt = [NP]

    def fresh():
        nxt[0] += 1
        return nxt[0] - 1

    rel = set()
    out = {}
    eps_in = {}
    trans = []
    cur = p0
    chain = []
    for sym in word:
        nx = fresh()
        chain.append((cur, sym, nx))
        cur = nx
    first = True
    for (a, sym, b) in chain:
        if first:
            trans.append((a, sym, b))
            first = False
        else:
            rel.add((a, sym, b))
            out.setdefault(a, []).append((sym, b))
    mid = {}

    def midstate(p2, y):
        key = (p2, y)
        if key not in mid:
            mid[key] = fresh()
        return mid[key]

    deferred = None
    while trans:
        t = trans.pop()
        if t in rel:
            continue
        p, g, x = t
        ss, rem = divmod(p, nst * 2) if p < NP else (None, None)
        if g >= 0 and g != BOT and p < NP:
            qq, sd_ = divmod(rem, 2)
            res = tab[(qq * 2 + sd_) * A + g]
            if res[0] not in ("LOOP", "HALT") and res[0] == "R" and left[ss][res[2]] is None:
                if deferred is None:
                    deferred = (ss, res[2])
                continue          # not added to rel: re-derived when the transition gets defined
        rel.add(t)
        if len(rel) > max_trans:
            return "TOO_BIG", None
        out.setdefault(p, []).append((g, x))
        if g == -1:
            eps_in.setdefault(x, []).append(p)
            for (g2, x2) in list(out.get(x, [])):
                if g2 != -1:
                    trans.append((p, g2, x2))
            continue
        if p >= NP:
            continue
        qq, sd_ = divmod(rem, 2)
        if g == BOT:
            m = midstate(p, 0)
            trans.append((p, 0, m))
            e = (m, BOT, x)
            if e not in rel:
                rel.add(e)
                out.setdefault(m, []).append((BOT, x))
                for p3 in eps_in.get(m, []):
                    trans.append((p3, BOT, x))
            continue
        res = tab[(qq * 2 + sd_) * A + g]
        if res[0] == "LOOP":
            continue
        if res[0] == "HALT":
            return "HALT", None
        d, q2, a2 = res
        if d == "R":
            trans.append((P(left[ss][a2], q2, 0), -1, x))
        else:
            gs = list(pred[ss])
            if ss == 0 and (0, 0) not in gs:
                gs.append((0, 0))
            for (s0, y) in gs:
                p2 = P(s0, q2, 1)
                m = midstate(p2, y)
                trans.append((p2, y, m))
                e = (m, a2, x)
                if e not in rel:
                    rel.add(e)
                    out.setdefault(m, []).append((a2, x))
                    for p3 in eps_in.get(m, []):
                        trans.append((p3, a2, x))
    if deferred is not None:
        return "DEFER", deferred
    return "OK", None


def search(machine, nmax, node_limit=2_000_000):
    """exhaustive lazy search; returns (status, info): ("NONE", nodes) = complete negative,
    ("FOUND", cert), ("INCOMPLETE", reason)."""
    nst, delta = ctl_lib.parse_machine(machine)
    tab = ctl_lib.macro_table(delta, nst, 1)
    nodes = 0
    stack = [[[None, None]]]          # partial DFAs (lists of rows); state count = len
    incomplete = None
    while stack:
        left = stack.pop()
        nodes += 1
        if nodes > node_limit:
            return "INCOMPLETE", "node limit (%d)" % node_limit
        st, info = saturate(nst, delta, tab, left)
        if st == "HALT":
            continue
        if st == "TOO_BIG":
            incomplete = "saturation too big"
            continue
        if st == "DEFER":
            s, a = info
        else:
            # OK: define the remaining transitions of states reachable via defined ones
            RL, todo = {0}, [0]
            while todo:
                x = todo.pop()
                for t in left[x]:
                    if t is not None and t not in RL:
                        RL.add(t)
                        todo.append(t)
            und = [(x, a) for x in sorted(RL) for a in range(2) if left[x][a] is None]
            if not und:
                full = [row[:] for row in left]
                # unreachable states cannot exist here (every state was created as a target)
                st2, cert = pds_complete.complete(machine, 1, full, 0, "L")
                if st2 == "FOUND":
                    ok, why = check_ctl.check(json.loads(json.dumps(cert)))
                    if ok:
                        return "FOUND", cert
                    return "INCOMPLETE", "pds certificate rejected by check_ctl: %s" % why
                if st2 != "NO_CERT":
                    incomplete = "pds_complete status %s" % st2
                # NO_CERT here would contradict monotonicity of the lazy saturation
                if st2 == "NO_CERT":
                    return "INCOMPLETE", "BUG: lazy saturation OK but pds_complete NO_CERT"
                continue
            s, a = und[0]
        used = len(left)
        for t in range(min(used + 1, nmax)):
            nl = [row[:] for row in left]
            if t == used:
                nl.append([None, None])
            nl[s][a] = t
            stack.append(nl)
    if incomplete:
        return "INCOMPLETE", incomplete
    return "NONE", nodes


def work(args):
    mid, mach, nmax, node_limit = args
    out = {"id": mid, "machine": mach, "nmax": nmax}
    cert = None
    for orient in ("orig", "mirror"):
        m = mach if orient == "orig" else pds_complete.mirror(mach)
        t0 = time.time()
        st, info = search(m, nmax, node_limit)
        rec = {"status": st, "secs": round(time.time() - t0, 2)}
        if st == "NONE":
            rec["nodes"] = info
        elif st == "INCOMPLETE":
            rec["reason"] = info
        elif st == "FOUND":
            cert = info if orient == "orig" else pds_complete.unmirror_cert(info, mach)
            ok, why = check_ctl.check(json.loads(json.dumps(cert)))
            rec["checked"] = ok
            if not ok:
                cert = None
                rec["status"] = "FOUND_BUT_INVALID"
        out[orient] = rec
        if cert:
            break
    return out, cert


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("machines")
    ap.add_argument("out")
    ap.add_argument("nmax", type=int)
    ap.add_argument("--procs", type=int, default=3)
    ap.add_argument("--nodes", type=int, default=2_000_000)
    a = ap.parse_args()
    ms = load(a.machines)
    jobs = [(mid, mach, a.nmax, a.nodes) for mid, mach in ms]
    t0 = time.time()
    nf = 0
    with open(a.out + ".attempts.jsonl", "a") as fa, open(a.out + ".found.jsonl", "a") as ff, \
            mp.Pool(a.procs) as pool:
        for i, (res, cert) in enumerate(pool.imap_unordered(work, jobs)):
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
