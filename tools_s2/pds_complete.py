#!/usr/bin/env python3
"""
pds_complete.py -- complete a FIXED left DFA into a macro-CTL certificate, or prove that no right
side exists for it.  (Forward dual of the FAR "direct" prover, generalised to k-cell blocks.)

With the left half abstracted to its left-DFA state s, the machine becomes a pushdown system:
  control p = (s, q, side),  stack = head block . right blocks (head outward) . BOT  (BOT = 0^inf)
  rules (from the macro table of h = (q, side, a)):
    R-exit (q2, a2):  (s,q,side) a  ->  (dL(s,a2), q2, 0)  eps              (pop)
    L-exit (q2, a2):  (s,q,side) a  ->  (s0, q2, 1)  y a2   for every reachable s0, letter y with
                      dL(s0, y) = s, and (0, 0) if s = 0 (empty left side)  (push)
    BOT:              p BOT -> p 0 BOT                                        (materialise a 0 block)
post*(start) is computed by Schwoon's saturation algorithm (P-automaton).  If a HALT head (p, a)
is reachable, NO certificate with this left DFA exists (the abstraction is exact for the checker's
semantics: the checker quantifies over the same reachable states).  Otherwise the right DFA is the
subset construction of the reversed P-automaton and the certificate is emitted in ctl-macro-v1
format -- and verified by check_ctl.py (which does not trust this code).
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ctl_lib


def reach_states(dfa):
    seen, st = {0}, [0]
    while st:
        s = st.pop()
        for t in dfa[s]:
            if t not in seen:
                seen.add(t)
                st.append(t)
    return seen


def complete(machine, k, left, start_steps=0, side="L", max_trans=3_000_000, want_cert=True):
    nst, delta = ctl_lib.parse_machine(machine)
    tab = ctl_lib.macro_table(delta, nst, k)
    A = 1 << k
    BOT = A
    n = len(left)
    RL = reach_states(left)
    pred = [[] for _ in range(n)]
    for s0 in RL:
        for y in range(A):
            pred[left[s0][y]].append((s0, y))
    NP = n * nst * 2

    def P(s, q, sd):
        return (s * nst + q) * 2 + sd

    # start configuration as initial P-automaton chain
    tape, pos, q = {}, 0, 0
    for _ in range(start_steps):
        t = delta[q, tape.get(pos, 0)]
        if t is None:
            return "HALTS_IN_PREFIX", None
        tape[pos] = t[0]; pos += t[1]; q = t[2]
    sd = 0 if side == "L" else 1
    base = pos if sd == 0 else pos - (k - 1)
    blk = lambda i: sum(tape.get(base + i * k + j, 0) << (k - 1 - j) for j in range(k))
    ones = [p for p, c in tape.items() if c]
    lo = min([(p - base) // k for p in ones] + [0])
    hi = max([(p - base) // k for p in ones] + [0])
    s = 0
    for i in range(lo, 0):
        s = left[s][blk(i)]
    word = [blk(i) for i in range(0, hi + 1)] + [BOT]
    p0 = P(s, q, sd)

    nxt = [NP]  # next fresh automaton state id

    def fresh():
        nxt[0] += 1
        return nxt[0] - 1

    rel = set()
    out = {}      # state -> list of (sym, target) in rel (sym = -1 for eps)
    eps_in = {}   # target state x -> list of P-states p with (p, eps, x) in rel
    trans = []
    cur = p0
    chain = []
    for i, sym in enumerate(word):
        nx = fresh()
        chain.append((cur, sym, nx))
        cur = nx
    final = cur
    first = True
    for (a, sym, b) in chain:
        if first:
            trans.append((a, sym, b))
            first = False
        else:
            rel.add((a, sym, b))
            out.setdefault(a, []).append((sym, b))
    mid = {}  # (p', y) -> intermediate state

    def midstate(p2, y):
        key = (p2, y)
        if key not in mid:
            mid[key] = fresh()
        return mid[key]

    halted = None
    left_seen = set()   # diagnostic only: left-DFA states of P-states that were processed
    while trans:
        t = trans.pop()
        if t in rel:
            continue
        rel.add(t)
        if len(rel) > max_trans:
            return "TOO_BIG", None
        p, g, x = t
        out.setdefault(p, []).append((g, x))
        if g == -1:  # eps transition p --eps--> x
            eps_in.setdefault(x, []).append(p)
            for (g2, x2) in list(out.get(x, [])):
                if g2 != -1:
                    trans.append((p, g2, x2))
            continue
        ss, rem = divmod(p, nst * 2)
        qq, sd_ = divmod(rem, 2)
        if p < NP:
            left_seen.add(ss)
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
            halted = (ss, qq, sd_, g)
            break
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
    if halted is not None:
        return "NO_CERT", {"halting_head": halted, "rel": len(rel), "left_seen": left_seen}
    if not want_cert:
        return "OK", {"rel": len(rel)}
    # --- right DFA: subset construction on the reversed automaton (non-P states only)
    into = {}  # (sym, target) -> set of sources (non-P sources only matter for T sets)
    for (a, g, b) in rel:
        if g >= 0:
            into.setdefault((g, b), set()).add(a)
    T0 = frozenset(a for a in into.get((BOT, final), ()) )
    states = {T0: 0}
    order = [T0]
    rdfa = []
    i = 0
    while i < len(order):
        T = order[i]
        row = []
        for xsym in range(A):
            U = set()
            for b in T:
                U |= into.get((xsym, b), set())
            U = frozenset(U)
            if U not in states:
                states[U] = len(order)
                order.append(U)
                if len(order) > 20000:
                    return "RIGHT_TOO_BIG", None
            row.append(states[U])
        rdfa.append(row)
        i += 1
    # acceptance: (s, q, side, a, r) iff exists (p, a, t) in rel with t in order[r]
    succ = {}
    for (a, g, b) in rel:
        if a < NP and g >= 0 and g != BOT:
            succ.setdefault((a, g), set()).add(b)
    acc = []
    for (pa, g), tg in succ.items():
        ss, rem = divmod(pa, nst * 2)
        qq, sd_ = divmod(rem, 2)
        for r, T in enumerate(order):
            if tg & T:
                acc.append([ss, qq, sd_, g, r])
    cert = {"format": "ctl-macro-v1", "machine": machine, "k": k,
            "start": {"steps": start_steps, "side": side},
            "left": [list(rw) for rw in left], "right": rdfa, "accept": sorted(acc)}
    return "FOUND", cert


def ngram_dfa(k, j):
    """left DFA remembering the last j blocks (state = tuple as integer, base 2^k); 0 = all-zero."""
    A = 1 << k
    N = A ** j
    return [[(s * A + a) % N for a in range(A)] for s in range(N)]


def mirror(machine):
    out = []
    for g in machine.split("_"):
        out.append("".join(t if "-" in t else t[0] + {"L": "R", "R": "L"}[t[1]] + t[2]
                           for t in (g[:3], g[3:])))
    return "_".join(out)


if __name__ == "__main__":
    import check_ctl
    mach, k, j = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    t = time.time()
    st, info = complete(mach, k, ngram_dfa(k, j))
    print(st, "%.2fs" % (time.time() - t), "" if st == "FOUND" else info)
    if st == "FOUND":
        print(check_ctl.check(json.loads(json.dumps(info))), "|right|=%d" % len(info["right"]))


def unmirror_cert(cert_m, machine):
    """Certificate for mirror(M) -> certificate for M (swap DFAs, bit-reverse block letters,
    flip head sides).  Untrusted like everything here: re-check with check_ctl."""
    k = cert_m["k"]
    A = 1 << k
    rev = [int(format(a, "0%db" % k)[::-1], 2) for a in range(A)]
    L = [[row[rev[a]] for a in range(A)] for row in cert_m["right"]]
    R = [[row[rev[a]] for a in range(A)] for row in cert_m["left"]]
    acc = sorted([r, q, 1 - sd, rev[a], s] for (s, q, sd, a, r) in cert_m["accept"])
    st = dict(cert_m.get("start", {"steps": 0, "side": "L"}))
    st["side"] = {"L": "R", "R": "L"}[st.get("side", "L")]
    return {"format": "ctl-macro-v1", "machine": machine, "k": k, "start": st,
            "left": L, "right": R, "accept": acc}


def runs_dfa(k, j, c):
    """Left DFA whose state is the list of the last j maximal runs (block letter, count capped at c)
    read so far (RepWL-style abstraction of the left half).  State 0 = one 'infinite' run of 0-blocks,
    so d(0, 0) = 0."""
    A = 1 << k
    init = ((0, c),)
    idx = {init: 0}
    order = [init]
    rows = []
    i = 0
    while i < len(order):
        st = order[i]
        row = []
        for a in range(A):
            if st[-1][0] == a:
                ns = st[:-1] + ((a, min(c, st[-1][1] + 1)),)
            else:
                ns = (st + ((a, 1),))[-j:]
            if ns not in idx:
                idx[ns] = len(order)
                order.append(ns)
                if len(order) > 200000:
                    raise MemoryError("runs_dfa too big")
            row.append(idx[ns])
        rows.append(row)
        i += 1
    return rows


def runsmod_dfa(k, j, c, p):
    """Like runs_dfa, but a run's count is exact up to c and then tracked modulo p
    (values c+1 .. c+p cycle).  State 0 = infinite run of 0-blocks (its count is the special value
    0, which stays 0), so d(0, 0) = 0."""
    A = 1 << k

    def inc(n):
        if n == 0:
            return 0
        n += 1
        return n if n <= c + p else c + 1
    init = ((0, 0),)
    idx = {init: 0}
    order = [init]
    rows = []
    i = 0
    while i < len(order):
        st = order[i]
        row = []
        for a in range(A):
            if st[-1][0] == a:
                ns = st[:-1] + ((a, inc(st[-1][1])),)
            else:
                ns = (st + ((a, 1),))[-j:]
            if ns not in idx:
                idx[ns] = len(order)
                order.append(ns)
                if len(order) > 200000:
                    raise MemoryError("runsmod_dfa too big")
            row.append(idx[ns])
        rows.append(row)
        i += 1
    return rows


def outer_runs_dfa(k, nr, c, p, j, max_states=200000):
    """Left DFA that remembers the FIRST nr runs of equal blocks read from the far (left) end -- each
    run's length exact below c, then c + (len - c) mod p -- and the last j blocks (window near the
    head).  Leading 0-blocks are absorbed (state 0, d(0, 0) = 0).  Targets invariants that depend on
    the length of the outermost run(s) of the tape, which the window families cannot see."""
    A = 1 << k

    def inc(v):
        return v + 1 if v + 1 < c else c + ((v + 1 - c) % p) if v >= c else c

    def win(w, a):
        return (w + (a,))[-j:] if j else ()
    init = ("z", (), None, 0, tuple([0] * j))   # phase, finished runs, current symbol, count, window
    idx = {init: 0}
    order = [init]
    rows = []
    i = 0
    while i < len(order):
        ph, done, cur, v, w = order[i]
        row = []
        for a in range(A):
            if ph == "z":
                ns = init if a == 0 else ("r", (), a, 1, win(w, a))
            elif ph == "r":
                if a == cur:
                    ns = ("r", done, cur, inc(v), win(w, a))
                elif len(done) + 1 < nr:
                    ns = ("r", done + ((cur, v),), a, 1, win(w, a))
                else:
                    ns = ("f", done + ((cur, v),), None, 0, win(w, a))
            else:
                ns = ("f", done, None, 0, win(w, a))
            if ns not in idx:
                idx[ns] = len(order)
                order.append(ns)
                if len(order) > max_states:
                    raise MemoryError("outer_runs_dfa too big")
            row.append(idx[ns])
        rows.append(row)
        i += 1
    return rows


def ngram_flag_dfa(k, j, c=1):
    """Product of the last-j-blocks DFA with a counter (capped at c) of NONZERO blocks that have
    scrolled out of the window.  With c >= 1 the abstraction knows when everything beyond the
    window is blank, so moving left cannot conjure a nonzero block out of the blank zone.
    State 0 = (all-zero window, 0)."""
    A = 1 << k
    N = A ** j
    idx = {(0, 0): 0}
    order = [(0, 0)]
    rows = []
    i = 0
    while i < len(order):
        w, f = order[i]
        row = []
        for a in range(A):
            out = w // (A ** (j - 1)) if j > 0 else a   # block leaving the window
            nw = (w * A + a) % N
            nf = min(c, f + (1 if out != 0 else 0))
            key = (nw, nf)
            if key not in idx:
                idx[key] = len(order)
                order.append(key)
            row.append(idx[key])
        rows.append(row)
        i += 1
    return rows
