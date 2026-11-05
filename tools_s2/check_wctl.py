#!/usr/bin/env python3
r"""
check_wctl.py -- standalone checker for WEIGHTED macro-block CTL certificates ("wctl-macro-v1"),
a macro-block generalisation of MITM-WFAR (Iijil) languages.  Standard library only.

    python3 check_wctl.py CERT.json ...      |     python3 check_wctl.py --jsonl FILE

Semantics: as ctl-macro-v1 (see check_ctl.py: k-cell blocks at fixed absolute positions, words
(u, h, v), left DFA reads u from the left end, right DFA reads v from the right end, word-level macro
steps with 0-block extension), plus integer weights on DFA transitions:
  "wleft"[s][a], "wright"[r][a]  (same shape as "left"/"right").
  WL(u) = sum of wleft along the left run on u, WR(v) = sum of wright along the right run on v,
  W(u, v) = WL(u) + WR(v).
  "accept": list of [s, q, side, a, r, lo, hi]  (lo/hi integers or null = -inf/+inf); several entries
  for the same tuple mean a union of intervals.
  L = { (u, h, v) : W(u, v) lies in an interval listed for (lam(u), h, rho(v)) }.

The checker computes, for every reachable DFA state, the exact range of achievable run weights
[minL(s), maxL(s)] (resp. [minR(r), maxR(r)]) by Bellman-Ford from state 0 (+-inf if a cycle can
grow it without bound).  All achievable weights lie in these ranges, so the following conditions are
sufficient (I = interval set of a tuple, Rng = range of achievable W for that situation,
"I + d" = shift):
  HALT:  halting head h: I(s,h,r) /\ [minL(s)+minR(r), maxL(s)+maxR(r)] is empty.
  R-exit h -> (q2, a2), all s, r, x, t = dL(s,a2), r1 = dR(r,x):
        W_post = W_pre - wright[r][x] + wleft[s][a2];
        (I(s,h,r1) /\ [minL(s)+minR(r)+wright[r][x], maxL(s)+maxR(r)+wright[r][x]]) + d  <=  I(t,(q2,0,x),r)
     empty right side (v = []): W = WL(u):
        (I(s,h,0) /\ [minL(s), maxL(s)]) + wleft[s][a2]  <=  I(t,(q2,0,0),0)
  L-exit h -> (q2, a2), all s, r, y, s1 = dL(s,y), r2 = dR(r,a2):
        W_post = W_pre - wleft[s][y] + wright[r][a2];
        (I(s1,h,r) /\ [minL(s)+minR(r)+wleft[s][y], ...max...]) + d  <=  I(s,(q2,1,y),r2)
     empty left side (u = []): W = WR(v):
        (I(0,h,r) /\ [minR(r), maxR(r)]) + wright[r][a2]  <=  I(0,(q2,1,0),r2)
  START: the start word (as in check_ctl.py) has its exact weight in I of its tuple.
Soundness: each condition quantifies over a superset of the real (word, successor) pairs, so L is
closed under macro steps, contains the start word and contains no word with a halting head.
"""
import json
import sys

from check_ctl import parse_machine, macro_step, reachable, start_word  # same semantics

INF = float("inf")


def weight_ranges(dfa, w):
    """exact [min, max] of run weights from state 0 to each reachable state (+-inf allowed)."""
    R = reachable(dfa)
    res = {}
    for sign in (1, -1):  # sign=1: min ; sign=-1: max (as -min of negated weights)
        dist = {s: INF for s in R}
        dist[0] = 0
        n = len(R)
        for it in range(n + 1):
            changed = False
            for s in R:
                if dist[s] == INF:
                    continue
                for a, t in enumerate(dfa[s]):
                    nd = dist[s] + sign * w[s][a]
                    if nd < dist[t]:
                        dist[t] = nd
                        changed = True
            if not changed:
                break
        # states whose distance can still decrease -> -inf, and everything reachable from them
        neg = set()
        for s in R:
            if dist[s] == INF:
                continue
            for a, t in enumerate(dfa[s]):
                if dist[s] + sign * w[s][a] < dist[t]:
                    neg.add(t)
        stack = list(neg)
        while stack:
            s = stack.pop()
            for t in dfa[s]:
                if t not in neg:
                    neg.add(t)
                    stack.append(t)
        for s in R:
            v = -INF if s in neg else dist[s]
            lo, hi = res.get(s, (None, None))
            if sign == 1:
                res[s] = (v, hi)
            else:
                res[s] = (lo, -v)
    return R, res


def iv_inter(I, lo, hi):
    out = []
    for (a, b) in I:
        x, y = max(a, lo), min(b, hi)
        if x <= y:
            out.append((x, y))
    return out


def iv_shift(I, d):
    return [(a + d, b + d) for (a, b) in I]


def iv_subset(I, J):
    """every interval of I is covered by the union of J (J intervals merged)."""
    Js = sorted(J)
    merged = []
    for (a, b) in Js:
        if merged and a <= merged[-1][1] + 1:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    for (a, b) in I:
        if not any(x <= a and b <= y for (x, y) in merged):
            return False
    return True


def check(cert):
    try:
        if cert.get("format") != "wctl-macro-v1":
            return False, "unknown format"
        nstates, delta = parse_machine(cert["machine"])
        k = int(cert["k"])
        if not 1 <= k <= 12:
            return False, "bad k"
        A = 1 << k
        left, right, wl, wr = cert["left"], cert["right"], cert["wleft"], cert["wright"]
        for dfa, w in ((left, wl), (right, wr)):
            if len(dfa) == 0 or len(w) != len(dfa):
                return False, "bad dfa/weights"
            for row, wrow in zip(dfa, w):
                if len(row) != A or len(wrow) != A:
                    return False, "bad row"
                for t, x in zip(row, wrow):
                    if not (isinstance(t, int) and 0 <= t < len(dfa) and isinstance(x, int)):
                        return False, "bad entry"
        I = {}
        for e in cert["accept"]:
            s, q, side, a, r = (int(x) for x in e[:5])
            lo = -INF if e[5] is None else int(e[5])
            hi = INF if e[6] is None else int(e[6])
            if not (0 <= s < len(left) and 0 <= q < nstates and side in (0, 1) and 0 <= a < A
                    and 0 <= r < len(right)) or lo > hi:
                return False, "bad accept entry"
            I.setdefault((s, q, side, a, r), []).append((lo, hi))
        RL, rngL = weight_ranges(left, wl)
        RR, rngR = weight_ranges(right, wr)
        get = lambda s, h, r: I.get((s,) + h + (r,), [])
        for q in range(nstates):
            for side in (0, 1):
                for a in range(A):
                    h = (q, side, a)
                    res = macro_step(delta, k, q, side, a)
                    if res[0] == "LOOP":
                        continue
                    if res[0] == "HALT":
                        for s in RL:
                            for r in RR:
                                rg = (rngL[s][0] + rngR[r][0], rngL[s][1] + rngR[r][1])
                                if iv_inter(get(s, h, r), *rg):
                                    return False, "HALT head %r accepted (s=%d r=%d)" % (h, s, r)
                        continue
                    d, q2, a2 = res
                    if d == "R":
                        for s in RL:
                            t = left[s][a2]
                            for r in RR:
                                for x in range(A):
                                    pre = get(s, h, right[r][x])
                                    if not pre:
                                        continue
                                    rg = (rngL[s][0] + rngR[r][0] + wr[r][x], rngL[s][1] + rngR[r][1] + wr[r][x])
                                    img = iv_shift(iv_inter(pre, *rg), wl[s][a2] - wr[r][x])
                                    if img and not iv_subset(img, get(t, (q2, 0, x), r)):
                                        return False, "R-closure fails h=%r s=%d r=%d x=%d" % (h, s, r, x)
                            pre = get(s, h, 0)
                            if pre:
                                img = iv_shift(iv_inter(pre, *rngL[s]), wl[s][a2])
                                if img and not iv_subset(img, get(t, (q2, 0, 0), 0)):
                                    return False, "R-closure (empty right) fails h=%r s=%d" % (h, s)
                    else:
                        for r in RR:
                            r2 = right[r][a2]
                            for s in RL:
                                for y in range(A):
                                    pre = get(left[s][y], h, r)
                                    if not pre:
                                        continue
                                    rg = (rngL[s][0] + rngR[r][0] + wl[s][y], rngL[s][1] + rngR[r][1] + wl[s][y])
                                    img = iv_shift(iv_inter(pre, *rg), wr[r][a2] - wl[s][y])
                                    if img and not iv_subset(img, get(s, (q2, 1, y), r2)):
                                        return False, "L-closure fails h=%r s=%d r=%d y=%d" % (h, s, r, y)
                            pre = get(0, h, r)
                            if pre:
                                img = iv_shift(iv_inter(pre, *rngR[r]), wr[r][a2])
                                if img and not iv_subset(img, get(0, (q2, 1, 0), r2)):
                                    return False, "L-closure (empty left) fails h=%r r=%d" % (h, r)
        st = cert.get("start", {"steps": 0, "side": "L"})
        u, h, v = start_word(nstates, delta, k, int(st.get("steps", 0)), {"L": 0, "R": 1}[st.get("side", "L")])
        s, W = 0, 0
        for x in u:
            W += wl[s][x]
            s = left[s][x]
        r = 0
        for x in reversed(v):
            W += wr[r][x]
            r = right[r][x]
        if not iv_inter(get(s, h, r), W, W):
            return False, "START word (weight %d) not accepted" % W
        return True, "ok (k=%d |left|=%d |right|=%d |accept|=%d)" % (k, len(left), len(right), len(cert["accept"]))
    except Exception as ex:
        return False, "exception: %r" % (ex,)


if __name__ == "__main__":
    args = sys.argv[1:]
    certs = []
    if args and args[0] == "--jsonl":
        certs = [json.loads(l) for l in open(args[1]) if l.strip()]
    else:
        certs = [json.load(open(p)) for p in args]
    bad = 0
    for c in certs:
        ok, why = check(c)
        bad += not ok
        print(c.get("machine"), "VALID" if ok else "INVALID", why)
    sys.exit(1 if bad else 0)
