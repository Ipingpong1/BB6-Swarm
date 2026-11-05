#!/usr/bin/env python3
"""
find_ctl_sat.py -- SAT search for macro-block CTL certificates (ctl-macro-v1, see check_ctl.py).

Unknowns: left DFA (n states), right DFA (m states) over the 2^k block alphabet, accepted set
X[s][h][r].  Constraints are exactly check_ctl's conditions, quantified over ALL DFA states
(stronger than reachable-only, hence sound), plus dL(0,0)=0 and dR(0,0)=0 which makes the
"empty side" cases special instances of the general ones.

Every solution is turned into a certificate (minimal accepted set via the forward fixpoint) and
re-verified with check_ctl.check before being reported.

    python3 find_ctl_sat.py MACHINE k n m [conflict_budget] [side]
"""
import itertools
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ctl_lib
import check_ctl
from pysat.solvers import Solver


class Enc:
    def __init__(self):
        self.nv = 0
        self.clauses = []

    def var(self):
        self.nv += 1
        return self.nv

    def exactly_one(self, lits):
        self.clauses.append(list(lits))
        # sequential / pairwise at-most-one
        if len(lits) <= 5:
            for a, b in itertools.combinations(lits, 2):
                self.clauses.append([-a, -b])
        else:
            prev = None
            for i, l in enumerate(lits):
                s = self.var()
                self.clauses.append([-l, s])
                if prev is not None:
                    self.clauses.append([-prev, s])
                    self.clauses.append([-prev, -l])
                prev = s


def build(tab, nstates, k, n, m, side=0, sym_break=True, normalize=True):
    A = 1 << k
    H = nstates * 2 * A
    e = Enc()
    L = [[[e.var() for t in range(n)] for a in range(A)] for s in range(n)]
    R = [[[e.var() for t in range(m)] for a in range(A)] for r in range(m)]
    X = [[[e.var() for r in range(m)] for h in range(H)] for s in range(n)]
    for s in range(n):
        for a in range(A):
            e.exactly_one(L[s][a])
    for r in range(m):
        for a in range(A):
            e.exactly_one(R[r][a])
    if normalize:
        e.clauses.append([L[0][0][0]])
        e.clauses.append([R[0][0][0]])
    if sym_break:
        # weak symmetry breaking: state t>0 must have a "parent" with smaller index
        for (D, sz) in ((L, n), (R, m)):
            for t in range(1, sz):
                e.clauses.append([D[s][a][t] for s in range(t) for a in range(A)])
    # start
    e.clauses.append([X[0][ctl_lib.hidx(0, side, 0, k)][0]])
    for h in range(H):
        res = tab[h]
        if res[0] == "LOOP":
            continue
        if res[0] == "HALT":
            for s in range(n):
                for r in range(m):
                    e.clauses.append([-X[s][h][r]])
            continue
        d, q2, a2 = res
        if d == "R":
            for s in range(n):
                for r in range(m):
                    for x in range(A):
                        h2 = (q2 * 2 + 0) * A + x
                        P = e.var()
                        for r1 in range(m):
                            e.clauses.append([-R[r][x][r1], -X[s][h][r1], P])
                        for t in range(n):
                            e.clauses.append([-P, -L[s][a2][t], X[t][h2][r]])
            if not normalize:  # empty right side: (s,h,0) -> (dL(s,a2), (q2,0,0-block), 0)
                for s in range(n):
                    for t in range(n):
                        e.clauses.append([-X[s][h][0], -L[s][a2][t], X[t][(q2 * 2) * A][0]])
        else:
            for s in range(n):
                for r in range(m):
                    for y in range(A):
                        h2 = (q2 * 2 + 1) * A + y
                        Q = e.var()
                        for s1 in range(n):
                            e.clauses.append([-L[s][y][s1], -X[s1][h][r], Q])
                        for r2 in range(m):
                            e.clauses.append([-Q, -R[r][a2][r2], X[s][h2][r2]])
            if not normalize:  # empty left side: (0,h,r) -> (0, (q2,1,0-block), dR(r,a2))
                for r in range(m):
                    for r2 in range(m):
                        e.clauses.append([-X[0][h][r], -R[r][a2][r2], X[0][(q2 * 2 + 1) * A][r2]])
    return e, L, R, X


def decode(model_set, D, sz, A):
    out = []
    for s in range(sz):
        row = []
        for a in range(A):
            ts = [t for t in range(sz) if D[s][a][t] in model_set]
            row.append(ts[0])
        out.append(row)
    return out


def search(machine, k, n, m, budget=200000, side=0, solver_name="cadical195", normalize=True):
    nstates, delta = ctl_lib.parse_machine(machine)
    tab = ctl_lib.macro_table(delta, nstates, k)
    e, L, R, X = build(tab, nstates, k, n, m, side, normalize=normalize)
    A = 1 << k
    with Solver(name=solver_name, bootstrap_with=e.clauses) as S:
        if budget:
            S.conf_budget(budget)
            r = S.solve_limited()
        else:
            r = S.solve()
        if r is None:
            return "TIMEOUT", None
        if not r:
            return "UNSAT", None
        model = set(l for l in S.get_model() if l > 0)
    left = decode(model, L, n, A)
    right = decode(model, R, m, A)
    st = (0, ctl_lib.hidx(0, side, 0, k), 0)
    acc, bad = ctl_lib.closure(tab, k, left, right, start=st)
    if acc is None:
        return "BUG", None
    cert = ctl_lib.make_cert(machine, k, left, right, acc, 0, "LR"[side],
                             extra={"tool": "find_ctl_sat", "n": n, "m": m})
    ok, why = check_ctl.check(json.loads(json.dumps(cert)))
    if not ok:
        return "BUG:" + why, cert
    return "FOUND", cert


if __name__ == "__main__":
    mach = sys.argv[1]
    k, n, m = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    budget = int(sys.argv[5]) if len(sys.argv) > 5 else 200000
    side = int(sys.argv[6]) if len(sys.argv) > 6 else 0
    t = time.time()
    st, cert = search(mach, k, n, m, budget, side)
    print(st, "%.1fs" % (time.time() - t))
    if cert:
        print(json.dumps(cert))
