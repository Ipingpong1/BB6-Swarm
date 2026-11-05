#!/usr/bin/env python3
"""
prestar.py -- pre* of the halting heads in the left-DFA pushdown abstraction (same system as
pds_complete), and a lie-finder that walks the REAL run (diagnostic / CEGAR helper, no claims).

Abstract config: control p = (s, q, side), stack = head block . right blocks . BOT.
pre*(HALT) via Schwoon's saturation (P-automaton, no eps transitions):
  initial: (p, a, ANY) for every halting head (p, a); ANY --x--> ANY (x letter), ANY --BOT--> FIN.
  pop rule  <p,a> -> <p',eps>       : add (p, a, p')
  push rule <p,g> -> <p2, y z>      : for every p2 --y--> m --z--> t in rel: add (p, g, t)
Membership of <p, a V BOT>: exists (p, a, t) in rel with t in B(V), B(V) = {t : t --V BOT--> FIN},
maintained incrementally as V is pushed/popped during the real run.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ctl_lib
import pds_complete


def build_rules(machine, k, left):
    nst, delta = ctl_lib.parse_machine(machine)
    tab = ctl_lib.macro_table(delta, nst, k)
    A = 1 << k
    BOT = A
    n = len(left)
    RL = pds_complete.reach_states(left)
    pred = [[] for _ in range(n)]
    for s0 in RL:
        for y in range(A):
            pred[left[s0][y]].append((s0, y))
    P = lambda s, q, sd: (s * nst + q) * 2 + sd
    pops, pushes, halts = [], [], []
    for s in range(n):
        for q in range(nst):
            for sd in range(2):
                p = P(s, q, sd)
                pushes.append((p, BOT, p, 0, BOT))
                for a in range(A):
                    res = tab[(q * 2 + sd) * A + a]
                    if res[0] == "LOOP":
                        continue
                    if res[0] == "HALT":
                        halts.append((p, a))
                        continue
                    d, q2, a2 = res
                    if d == "R":
                        pops.append((p, a, P(left[s][a2], q2, 0)))
                    else:
                        gs = list(pred[s])
                        if s == 0 and (0, 0) not in gs:
                            gs.append((0, 0))
                        for (s0, y) in gs:
                            pushes.append((p, a, P(s0, q2, 1), y, a2))
    return tab, nst, P, pops, pushes, halts, pred


def pre_star(machine, k, left, max_rel=5_000_000):
    tab, nst, P, pops, pushes, halts, pred = build_rules(machine, k, left)
    A = 1 << k
    BOT = A
    NP = len(left) * nst * 2
    ANY, FIN = NP, NP + 1
    rel = set()
    out = {}   # state -> {sym: set(targets)}
    trans = [(p, a, ANY) for (p, a) in halts]
    for x in range(A):
        trans.append((ANY, x, ANY))
    trans.append((ANY, BOT, FIN))
    for (p, a, p2) in pops:
        trans.append((p, a, p2))
    # index push rules by (p2, y): rule (p, g, p2, y, z)
    by_head = {}
    for (p, g, p2, y, z) in pushes:
        by_head.setdefault((p2, y), []).append((p, g, z))
    # derived "normal" rules <p,g> -> <m, z> created when p2 --y--> m appears
    normal = {}  # (m, z) -> list of (p, g)
    while trans:
        t = trans.pop()
        if t in rel:
            continue
        rel.add(t)
        if len(rel) > max_rel:
            return None
        q, g, q2 = t
        out.setdefault(q, {}).setdefault(g, set()).add(q2)
        for (p1, g1) in normal.get((q, g), ()):
            trans.append((p1, g1, q2))
        for (p, g0, z) in by_head.get((q, g), ()):
            # push rule <p,g0> -> <q, g z> and q --g--> q2: derived rule <p,g0> -> <q2, z>
            lst = normal.setdefault((q2, z), [])
            if (p, g0) not in lst:
                lst.append((p, g0))
                for q3 in list(out.get(q2, {}).get(z, ())):
                    trans.append((p, g0, q3))
    return {"rel": rel, "out": out, "FIN": FIN, "ANY": ANY, "tab": tab, "nst": nst, "pred": pred, "P": P}


def walk_lie(machine, k, left, pre, max_macro=200000):
    """Walk the real run; return (U_before, s0, y_guess) for the first lie, or None."""
    A = 1 << k
    BOT = A
    out, FIN, tab, P = pre["out"], pre["FIN"], pre["tab"], pre["P"]
    # into-index for B-set maintenance: B(xV) = {t : exists t --x--> t' with t' in B(V)}
    into = {}
    for q, d in out.items():
        for g, ts in d.items():
            for t2 in ts:
                into.setdefault((g, t2), set()).add(q)
    B0 = frozenset(into.get((BOT, FIN), set()))
    Bstack = [B0]   # Bstack[i] = B(bottom i blocks of V); V stored top-first in Vlist reversed
    V = []          # right blocks, V[-1] is the block next to the head (top of stack)

    def pushV(x):
        Bt = Bstack[-1]
        nb = set()
        for t2 in Bt:
            nb |= into.get((x, t2), set())
        Bstack.append(frozenset(nb))
        V.append(x)

    def popV():
        Bstack.pop()
        return V.pop()

    def doomed(s, q, sd, a):
        p = P(s, q, sd)
        return bool(out.get(p, {}).get(a, set()) & Bstack[-1])

    U = []
    lamstack = [0]  # lam of prefixes of U
    h = (0, 0, 0)
    if not doomed(0, 0, 0, 0):
        return "start_not_doomed"
    for step in range(max_macro):
        q, sd, a = h
        s = lamstack[-1]
        res = tab[(q * 2 + sd) * A + a]
        if res[0] in ("LOOP", "HALT"):
            return res[0]
        d, q2, a2 = res
        if d == "R":
            U.append(a2)
            lamstack.append(left[s][a2])
            x = popV() if V else 0
            h = (q2, 0, x)
            if not doomed(lamstack[-1], q2, 0, x):
                return "R_not_doomed?"   # cannot happen if pre* is right
        else:
            Ub = list(U)
            y = U.pop() if U else 0
            if len(lamstack) > 1:
                lamstack.pop()
            pushV(a2)
            h = (q2, 1, y)
            if doomed(lamstack[-1], q2, 1, y):
                continue
            # real successor escaped: find a doomed guess
            gs = list(pre["pred"][s])
            if s == 0 and (0, 0) not in gs:
                gs.append((0, 0))
            for (s0, gy) in gs:
                if doomed(s0, q2, 1, gy):
                    return (Ub, s0, gy)
            return "no_doomed_guess?"
    return "walk_limit"


def doomed_bfs(machine, k, left, pre, start, limit=2_000_000):
    """BFS over abstract configurations restricted to DOOMED ones (members of pre*).
    start = (s, q, side, stack tuple incl. head block, without BOT).  Returns (path, parent map)."""
    A = 1 << k
    BOT = A
    out, FIN, tab, P = pre["out"], pre["FIN"], pre["tab"], pre["P"]
    into = {}
    for q, d in out.items():
        for g, ts in d.items():
            for t2 in ts:
                into.setdefault((g, t2), set()).add(q)
    memo = {(): frozenset(into.get((BOT, FIN), set()))}

    def B(st):  # st = right blocks below the head block (tuple, top first)
        if st in memo:
            return memo[st]
        below = B(st[1:])
        nb = set()
        for t2 in below:
            nb |= into.get((st[0], t2), set())
        r = frozenset(nb)
        if len(memo) < 3_000_000:
            memo[st] = r
        return r

    def doomed(c):
        s, q, sd, st = c
        return bool(out.get(P(s, q, sd), {}).get(st[0], set()) & B(st[1:]))

    from collections import deque
    pred = pre["pred"]
    if not doomed(start):
        return None, {"reason": "start not doomed"}
    par = {start: None}
    dq = deque([start])
    while dq:
        c = dq.popleft()
        s, q, sd, st = c
        res = tab[(q * 2 + sd) * A + st[0]]
        if res[0] == "HALT":
            path = []
            while c is not None:
                path.append(c)
                c = par[c][0] if par[c] else None
            return path[::-1], par
        if res[0] == "LOOP":
            continue
        d, q2, a2 = res
        if d == "R":
            rest = st[1:] or (0,)
            nxt = [((left[s][a2], q2, 0, rest), ("R", a2))]
        else:
            gs = list(pred[s]) + ([(0, 0)] if s == 0 and (0, 0) not in pred[s] else [])
            nxt = [((s0, q2, 1, (y, a2) + st[1:]), ("L", y)) for (s0, y) in gs]
        for n, how in nxt:
            if n not in par and doomed(n):
                par[n] = (c, how)
                dq.append(n)
                if len(par) > limit:
                    return None, {"reason": "limit"}
    return None, {"reason": "exhausted?"}
