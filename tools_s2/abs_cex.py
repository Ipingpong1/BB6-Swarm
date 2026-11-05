#!/usr/bin/env python3
"""
abs_cex.py -- shortest abstract counterexample for a fixed left DFA (diagnostic only, no claims).
BFS over abstract configurations (s, q, side, stack) of the pushdown system used by pds_complete
(stack = head block . right blocks, bounded height), to a halting head.  Prints the path as
concrete-looking words: left side shown as the DFA state, right side explicit.  Then replays the
REAL machine and reports the first macro step where the abstract path's guessed left block differs
from the real one.

    python3 abs_cex.py MACHINE k family j [c]       family = ngram | runs
"""
import sys, os
from collections import deque
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ctl_lib, pds_complete


def bfs(machine, k, left, maxh=40, limit=2_000_000):
    ns, de = ctl_lib.parse_machine(machine)
    tab = ctl_lib.macro_table(de, ns, k)
    A = 1 << k
    RL = pds_complete.reach_states(left)
    pred = {s: [] for s in range(len(left))}
    for s0 in RL:
        for y in range(A):
            pred[left[s0][y]].append((s0, y))
    start = (0, 0, 0, (0,))
    par = {start: None}
    dq = deque([start])
    while dq:
        c = dq.popleft()
        s, q, sd, st = c
        a = st[0]
        res = tab[(q * 2 + sd) * A + a]
        if res[0] == "HALT":
            path = []
            while c is not None:
                path.append(c)
                c = par[c][0] if par[c] else None
            return path[::-1], par
        if res[0] == "LOOP":
            continue
        d, q2, a2 = res
        nxt = []
        if d == "R":
            rest = st[1:] or (0,)
            nxt.append(((left[s][a2], q2, 0, rest), ("R", a2)))
        else:
            if len(st) + 1 > maxh:
                continue
            gs = list(pred[s]) + ([(0, 0)] if s == 0 else [])
            for (s0, y) in gs:
                nxt.append(((s0, q2, 1, (y, a2) + st[1:]), ("L", y)))
        for (n, how) in nxt:
            if n not in par:
                par[n] = (c, how)
                dq.append(n)
                if len(par) > limit:
                    return None, par
    return None, par


if __name__ == "__main__":
    m, k, fam, j = sys.argv[1], int(sys.argv[2]), sys.argv[3], int(sys.argv[4])
    c = int(sys.argv[5]) if len(sys.argv) > 5 else 3
    left = pds_complete.ngram_dfa(k, j) if fam == "ngram" else pds_complete.runs_dfa(k, j, c)
    path, par = bfs(m, k, left)
    if path is None:
        print("no abstract counterexample found within limits (explored %d)" % len(par))
        sys.exit()
    print("abstract path length (macro steps):", len(path) - 1)
    # replay the real machine at macro level from the same start and compare left guesses
    ns, de = ctl_lib.parse_machine(m)
    tab = ctl_lib.macro_table(de, ns, k)
    A = 1 << k
    U, V, h = [], [], (0, 0, 0)
    for i in range(1, len(path)):
        how = par[path[i]][1]
        q, sd, a = h
        res = tab[(q * 2 + sd) * A + a]
        d, q2, a2 = res
        if d == "R":
            U.append(a2)
            x = V.pop(0) if V else 0
            h = (q2, 0, x)
        else:
            y = U.pop() if U else 0
            V.insert(0, a2)
            h = (q2, 1, y)
            lam = 0
            for b in U:
                lam = left[lam][b]
            if how[1] != y or path[i][0] != lam:
                print("diverges at abstract step %d: abstraction guessed (left state %d, block %s), real is (state %d, block %s)"
                      % (i, path[i][0], format(how[1], "0%db" % k), lam, format(y, "0%db" % k)))
                print("real left part at that moment (blocks, far left first):",
                      " ".join(format(b, "0%db" % k) for b in U[-40:]))
                break
    else:
        print("abstract path coincides with the real run?! (would mean the machine halts)")
