#!/usr/bin/env python3
"""
cegar.py -- counterexample-guided refinement of the LEFT DFA for macro CTL certificates.

Loop:  left DFA --pds_complete--> FOUND (certificate, verified by check_ctl)  or  NO_CERT.
On NO_CERT: shortest abstract counterexample (abs_cex.bfs); replay the real machine; at the first
step where the abstraction's (predecessor state, guessed block) differs from reality, the real left
word U and a spurious left word U' = W.y (W = shortest word reaching the guessed predecessor state)
are both mapped to the same DFA state.  Add the separation constraint lam(U) != lam(U') and learn the
smallest DFA (SAT, prefix-tree encoding) satisfying all constraints so far.  Repeat.
Heuristic search only: soundness rests entirely on check_ctl.

    python3 cegar.py MACHINE k [iters] [orient]
"""
import json
import os
import sys
import time
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ctl_lib
import pds_complete
import abs_cex
import check_ctl
from pysat.solvers import Solver


def learn_dfa(pairs, A, max_states=40, budget=200000, start_n=1):
    """smallest DFA (state 0 initial, d(0,0)=0) mapping each pair (U, U') to different states."""
    # prefix tree
    nodes = {(): 0}
    edges = []
    for (u, v) in pairs:
        for w in (u, v):
            for i in range(1, len(w) + 1):
                p = tuple(w[:i])
                if p not in nodes:
                    nodes[p] = len(nodes)
                    edges.append((nodes[tuple(w[:i - 1])], w[i - 1], nodes[p]))
    for n in range(max(1, start_n), max_states + 1):
        nv = [0]

        def var():
            nv[0] += 1
            return nv[0]
        X = [[var() for q in range(n)] for _ in nodes]
        D = [[[var() for t in range(n)] for a in range(A)] for q in range(n)]
        cl = []
        for row in X:
            cl.append(row[:])
        for q in range(n):
            for a in range(A):
                cl.append(D[q][a][:])
                for t1 in range(n):
                    for t2 in range(t1 + 1, n):
                        cl.append([-D[q][a][t1], -D[q][a][t2]])
        cl.append([X[0][0]])
        cl.append([D[0][0][0]])
        for (p, a, c) in edges:
            for q in range(n):
                for t in range(n):
                    cl.append([-X[p][q], -D[q][a][t], X[c][t]])
        for (u, v) in pairs:
            iu, iv = nodes[tuple(u)], nodes[tuple(v)]
            for q in range(n):
                cl.append([-X[iu][q], -X[iv][q]])
        # symmetry breaking (weak): every state t > 0 has a parent with smaller index
        for t in range(1, n):
            cl.append([D[q][a][t] for q in range(t) for a in range(A)])
        with Solver(name="cadical195", bootstrap_with=cl) as S:
            S.conf_budget(budget)
            r = S.solve_limited()
            if r is None:
                return None
            if r:
                m = set(l for l in S.get_model() if l > 0)
                return [[next(t for t in range(n) if D[q][a][t] in m) for a in range(A)] for q in range(n)]
    return None


def shortest_word(left, target):
    """BFS word from state 0 to target."""
    prev = {0: None}
    dq = deque([0])
    while dq:
        s = dq.popleft()
        if s == target:
            break
        for a, t in enumerate(left[s]):
            if t not in prev:
                prev[t] = (s, a)
                dq.append(t)
    if target not in prev:
        return None
    w = []
    s = target
    while prev[s] is not None:
        s, a = prev[s]
        w.append(a)
    return w[::-1]


def find_lie(machine, k, left, path, par):
    ns, de = ctl_lib.parse_machine(machine)
    tab = ctl_lib.macro_table(de, ns, k)
    A = 1 << k
    # explicit replay
    U, V, h = [], [], (0, 0, 0)
    for i in range(1, len(path)):
        how = par[path[i]][1]
        q, sd, a = h
        d, q2, a2 = tab[(q * 2 + sd) * A + a]
        if d == "R":
            U.append(a2)
            x = V.pop(0) if V else 0
            h = (q2, 0, x)
        else:
            Ubefore = list(U)
            y = U.pop() if U else 0
            V.insert(0, a2)
            h = (q2, 1, y)
            lam = 0
            for b in U:
                lam = left[lam][b]
            s0, gy = path[i][0], how[1]
            if gy != y or s0 != lam:
                W = shortest_word(left, s0)
                if W is None:
                    return None
                return Ubefore, W + [gy]
    return None


def cegar(machine, k, iters=40, side="L", verbose=False, max_states=40, doomed_fallback=False):
    A = 1 << k
    pairs = []
    left = [[0] * A]
    hist = []
    for it in range(iters):
        st, info = pds_complete.complete(machine, k, left, 0, side, max_trans=2_000_000)
        hist.append((len(left), st))
        if st == "FOUND":
            ok, why = check_ctl.check(json.loads(json.dumps(info)))
            return (info if ok else None), hist
        if st != "NO_CERT":
            return None, hist
        path, par = abs_cex.bfs(machine, k, left, maxh=80, limit=1_500_000)
        if path is None and doomed_fallback:
            # plain BFS drowns in non-doomed branches: restrict it to abstractly doomed configs (pre*)
            import prestar
            pre = prestar.pre_star(machine, k, left)
            if pre is not None:
                path, par = prestar.doomed_bfs(machine, k, left, pre, (0, 0, 0, (0,)), limit=4_000_000)
                if path is None:
                    par = None
        if path is None:
            hist.append(("no_cex_found",))
            return None, hist
        lie = find_lie(machine, k, left, path, par)
        if lie is None:
            hist.append(("no_lie",))
            return None, hist
        U, U2 = lie
        if tuple(U) == tuple(U2):
            hist.append(("same_word",))
            return None, hist
        pairs.append((U, U2))
        new = learn_dfa(pairs, A, max_states=max_states, start_n=len(left))
        if new is None:
            hist.append(("learn_failed", len(pairs)))
            return None, hist
        if verbose:
            print("iter %d: |left|=%d -> %d, pair %s | %s" % (it, len(left), len(new),
                  "".join(map(str, U[-20:])), "".join(map(str, U2[-20:]))), flush=True)
        left = new
    return None, hist


if __name__ == "__main__":
    m, k = sys.argv[1], int(sys.argv[2])
    iters = int(sys.argv[3]) if len(sys.argv) > 3 else 40
    orient = sys.argv[4] if len(sys.argv) > 4 else "orig"
    mm = m if orient == "orig" else pds_complete.mirror(m)
    t = time.time()
    c, hist = cegar(mm, k, iters, verbose=True)
    print("RESULT", "FOUND" if c else "none", "%.1fs" % (time.time() - t), hist[-3:])
