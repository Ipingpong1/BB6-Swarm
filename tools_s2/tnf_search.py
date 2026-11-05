#!/usr/bin/env python3
"""
tnf_search.py -- TNF-style enumeration of PARTIAL DFA pairs for macro-block CTLs (in the spirit of
MITM-WFAR's base-DFA enumeration, here over k-cell blocks).

All transitions start undefined (= a dead sink D, never accepted).  We compute the forward closure
of the start tuple using only defined transitions; as soon as the closure needs an undefined
transition (a successor tuple would contain D), we branch on its target: every existing state, or
one new state (bounded by max states).  Only block letters that actually occur get defined, so the
search depth is bounded by the number of *needed* transitions, not by n * 2^k.

If a complete base (closure without D) has no halting tuple -> plain certificate (ctl-macro-v1).
Optionally (weights=True) bases whose closure contains halting tuples are tried with WFAR-style
weights (one left/right transition pair weighted +1/+-1) -> wctl-macro-v1 certificate.
Every certificate is verified with check_ctl / check_wctl before being reported.

    python3 tnf_search.py MACHINE k maxN maxM maxT [node_limit] [weights]
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ctl_lib
import check_ctl


class Need(Exception):
    def __init__(self, side, s, a):
        self.side, self.s, self.a = side, s, a


class Halts(Exception):
    pass


def closure_partial(tab, k, L, R, start, prune_halt=True):
    """L, R: dicts (state, letter) -> state (undefined = dead sink).  Processes every tuple that does
    not need an undefined transition first.  The partial closure only grows when transitions are
    added (monotone), so if it already contains a halting tuple the whole subtree is dead:
    raises Halts (when prune_halt).  Otherwise raises Need for the first blocked transition, or
    returns (acc, halting_tuples) when nothing is blocked."""
    A = 1 << k
    predR, predL = {}, {}
    for (r, x), t in R.items():
        predR.setdefault(t, []).append((r, x))
    for (s, y), t in L.items():
        predL.setdefault(t, []).append((s, y))
    acc = {start}
    work = [start]
    halts = []
    blocked = None
    while work:
        s, h, r = work.pop()
        res = tab[h]
        if res[0] == "LOOP":
            continue
        if res[0] == "HALT":
            if prune_halt:
                raise Halts()
            halts.append((s, h, r))
            continue
        d, q2, a2 = res
        new = []
        if d == "R":
            t = L.get((s, a2))
            if t is None:
                if blocked is None:
                    blocked = Need("L", s, a2)
                continue
            for (r0, x) in predR.get(r, ()):
                new.append((t, (q2 * 2) * A + x, r0))
            if r == 0:
                new.append((t, (q2 * 2) * A, 0))
        else:
            r2 = R.get((r, a2))
            if r2 is None:
                if blocked is None:
                    blocked = Need("R", r, a2)
                continue
            for (s0, y) in predL.get(s, ()):
                new.append((s0, (q2 * 2 + 1) * A + y, r2))
            if s == 0:
                new.append((0, (q2 * 2 + 1) * A, r2))
        for e in new:
            if e not in acc:
                acc.add(e)
                work.append(e)
    if blocked is not None:
        raise blocked
    return acc, halts


def to_full(D, nstates, A):
    """partial dict -> full table with an explicit dead sink (index nstates) if needed."""
    full = [[None] * A for _ in range(nstates)]
    dead = None
    for s in range(nstates):
        for a in range(A):
            t = D.get((s, a))
            if t is None:
                dead = nstates
                t = dead
            full[s][a] = t
    if dead is not None:
        full.append([dead] * A)
    return full


def search(machine, k, maxN, maxM, maxT, node_limit=20000, side=0, weights=False, wtries=None):
    nst, delta = ctl_lib.parse_machine(machine)
    tab = ctl_lib.macro_table(delta, nst, k)
    A = 1 << k
    start = (0, ctl_lib.hidx(0, side, 0, k), 0)
    stats = {"nodes": 0, "bases": 0, "wtried": 0}
    best = [None]

    def finish(L, R, nL, nR, acc):
        left, right = to_full(L, nL, A), to_full(R, nR, A)
        cert = ctl_lib.make_cert(machine, k, left, right, acc, 0, "LR"[side],
                                 extra={"tool": "tnf_search", "maxT": maxT})
        ok, why = check_ctl.check(json.loads(json.dumps(cert)))
        return cert if ok else None

    def try_weights(L, R, nL, nR):
        import wctl_lib, check_wctl
        left, right = to_full(L, nL, A), to_full(R, nR, A)
        lt = sorted(L.keys())
        rt = sorted(R.keys())
        for (sl, al) in lt:
            for (sr, ar) in rt:
                for sign in (1, -1):
                    wl = [[0] * A for _ in left]
                    wr = [[0] * A for _ in right]
                    wl[sl][al] = 1
                    wr[sr][ar] = sign
                    stats["wtried"] += 1
                    I, why = wctl_lib.wclosure(tab, k, left, right, wl, wr, start, 0)
                    if I is not None:
                        cert = wctl_lib.make_wcert(machine, k, left, right, wl, wr, I, 0, "LR"[side])
                        ok, msg = check_wctl.check(json.loads(json.dumps(cert)))
                        if ok:
                            return cert
        return None

    def rec(L, R, nL, nR):
        if best[0] is not None or stats["nodes"] >= node_limit:
            return
        stats["nodes"] += 1
        try:
            acc, halts = closure_partial(tab, k, L, R, start, prune_halt=not weights)
        except Halts:
            stats["pruned"] = stats.get("pruned", 0) + 1
            return
        except Need as nd:
            if len(L) + len(R) >= maxT:
                return
            if nd.side == "L":
                for t in range(nL + (1 if nL < maxN else 0)):
                    if (nd.s, nd.a) == (0, 0) and t != 0:
                        continue  # d(0, 0) = 0 normalisation
                    L2 = dict(L); L2[(nd.s, nd.a)] = t
                    rec(L2, R, max(nL, t + 1), nR)
                    if best[0] is not None:
                        return
            else:
                for t in range(nR + (1 if nR < maxM else 0)):
                    if (nd.s, nd.a) == (0, 0) and t != 0:
                        continue
                    R2 = dict(R); R2[(nd.s, nd.a)] = t
                    rec(L, R2, nL, max(nR, t + 1))
                    if best[0] is not None:
                        return
            return
        stats["bases"] += 1
        if not halts:
            best[0] = finish(L, R, nL, nR, acc)
            return
        if weights:
            c = try_weights(L, R, nL, nR)
            if c is not None:
                best[0] = c

    # d(0,0) = 0 on both sides from the start (zero padding)
    rec({(0, 0): 0}, {(0, 0): 0}, 1, 1)
    return best[0], stats


if __name__ == "__main__":
    mach, k, maxN, maxM, maxT = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
    nl = int(sys.argv[6]) if len(sys.argv) > 6 else 20000
    w = len(sys.argv) > 7 and sys.argv[7] == "w"
    t = time.time()
    for side in (0, 1) if k > 1 else (0,):
        c, st = search(mach, k, maxN, maxM, maxT, nl, side, w)
        print("side", side, "FOUND" if c else "none", st, "%.1fs" % (time.time() - t))
        if c:
            print(json.dumps(c)[:300])
            break


def search_id(machine, k, maxsize, maxT, node_budget, side=0, weights=False):
    """Iterative deepening over DFA sizes n = m = 1..maxsize (plus the dead sink).  Returns
    (cert, info) where info["exhausted"] = largest size whose tree was fully explored (so no
    certificate of that kind exists for this k/side/maxT), info["nodes"] = total nodes."""
    used = 0
    exhausted = 0
    for sz in range(1, maxsize + 1):
        left = node_budget - used
        if left <= 0:
            break
        c, st = search(machine, k, sz, sz, maxT, left, side, weights)
        used += st["nodes"]
        if c is not None:
            return c, {"size": sz, "nodes": used, "exhausted": exhausted}
        if st["nodes"] < left:
            exhausted = sz
        else:
            break
    return None, {"nodes": used, "exhausted": exhausted}
