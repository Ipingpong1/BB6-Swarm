"""Small DFA utilities: minimization, closure check with counterexamples (learner side).
The *independent* certificate checker is check_dfa.py (no shared code)."""
from collections import deque

def minimize(N, start, acc, delta, nsym):
    """Moore partition refinement on the reachable part. Returns (N', start', acc', delta')."""
    # reachable
    reach = [False] * N; reach[start] = True; dq = deque([start]); order = []
    while dq:
        s = dq.popleft(); order.append(s)
        for a in range(nsym):
            t = delta[s][a]
            if not reach[t]:
                reach[t] = True; dq.append(t)
    idx = {s: i for i, s in enumerate(order)}
    d = [[idx[delta[s][a]] for a in range(nsym)] for s in order]
    A = [s in acc for s in order]
    n = len(order)
    cls = [1 if A[i] else 0 for i in range(n)]
    ncls = len(set(cls))
    while True:
        sig = {}
        new = [0] * n
        for i in range(n):
            key = (cls[i],) + tuple(cls[d[i][a]] for a in range(nsym))
            if key not in sig:
                sig[key] = len(sig)
            new[i] = sig[key]
        if len(sig) == ncls:
            cls = new
            break
        cls = new; ncls = len(sig)
    M = ncls
    nd = [None] * M; nacc = set()
    for i in range(n):
        c = cls[i]
        if nd[c] is None:
            nd[c] = [cls[d[i][a]] for a in range(nsym)]
        if A[i]: nacc.add(c)
    return M, cls[0], nacc, nd

def closure_check(n, T, N, s0, F, d, maxcex=1):
    """Same conditions as check_dfa.py, but returns a counterexample:
       ('C0', None) | ('C1', word) | ('C2', word_in_L, succ_word_not_in_L) | None if closed.
       Words are lists of symbol indices."""
    H = lambda q, b: 2 + 2 * q + b
    # BFS over {0,1} from s0 with parents -> shortest prefix to each Pre state
    par = {s0: None}; dq = deque([s0])
    while dq:
        s = dq.popleft()
        for a in (0, 1):
            t = d[s][a]
            if t not in par:
                par[t] = (s, a); dq.append(t)
    def prefix(s):
        w = []
        while par[s] is not None:
            s, a = par[s]; w.append(a)
        return w[::-1]
    def acc_suffix(x):
        # shortest {0,1}-word from x to F, or None
        if x in F: return []
        p = {x: None}; dq = deque([x])
        while dq:
            s = dq.popleft()
            for a in (0, 1):
                t = d[s][a]
                if t not in p:
                    p[t] = (s, a)
                    if t in F:
                        w = []
                        while p[t] is not None:
                            t, b = p[t]; w.append(b)
                        return w[::-1]
                    dq.append(t)
        return None
    cache = {}
    def incl_cex(x, y):
        if (x, y) in cache: return cache[(x, y)]
        p = {(x, y): None}; dq = deque([(x, y)]); res = None
        while dq:
            a, b = dq.popleft()
            if a in F and b not in F:
                w = []; k = (a, b)
                while p[k] is not None:
                    k, c = p[k]; w.append(c)
                res = w[::-1]; break
            for c in (0, 1):
                k2 = (d[a][c], d[b][c])
                if k2 not in p:
                    p[k2] = ((a, b), c); dq.append(k2)
        cache[(x, y)] = res
        return res
    if d[s0][H(0, 0)] not in F:
        return ('C0', None)
    pre = list(par.keys())
    for q in range(n):
        for b in range(2):
            if T[q][b] is None:
                h = H(q, b)
                for s in pre:
                    suf = acc_suffix(d[s][h])
                    if suf is not None:
                        return ('C1', prefix(s) + [h] + suf)
    found = []
    def rec(w1, w2):
        found.append(('C2', w1, w2))
        return len(found) >= maxcex
    for q in range(n):
        for b in range(2):
            h = H(q, b); tr = T[q][b]
            for s in pre:
                if tr is None:
                    suf = acc_suffix(d[s][h])
                    if suf is not None:
                        return ('C1', prefix(s) + [h] + suf)
                    continue
                w, mv, q2 = tr
                if mv == 1:
                    for c in (0, 1):
                        cex = incl_cex(d[d[s][h]][c], d[d[s][w]][H(q2, c)])
                        if cex is not None:
                            u = prefix(s)
                            if rec(u + [h, c] + cex, u + [w, H(q2, c)] + cex): return found
                    if d[s][h] in F and d[d[s][w]][H(q2, 0)] not in F:
                        u = prefix(s)
                        if rec(u + [h], u + [w, H(q2, 0)]): return found
                else:
                    for c in (0, 1):
                        cex = incl_cex(d[d[s][c]][h], d[d[s][H(q2, c)]][w])
                        if cex is not None:
                            u = prefix(s)
                            if rec(u + [c, h] + cex, u + [H(q2, c), w] + cex): return found
            if tr is not None and tr[1] == -1:
                w, mv, q2 = tr
                cex = incl_cex(d[s0][h], d[d[s0][H(q2, 0)]][w])
                if cex is not None:
                    if rec([h] + cex, [H(q2, 0), w] + cex): return found
    return found if found else None
