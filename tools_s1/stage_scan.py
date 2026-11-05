#!/usr/bin/env python3
"""s1-triage: stage growth from compact macrosim phase events (MACROSIM_PHASE_COMPACT=1), without shape keys.

Events (MACROSIM_PHASE with MACROSIM_PHASE_COMPACT=1: shape-change filtered sweep ends, see macrosim.c phase_event): [steps, side, state, W, nruns, top3], top3 =
the 3 largest merged runs "blk^cnt@index". For every block B that is ever the largest run:
  - a B-visit = a maximal stretch of consecutive events in which B is the largest run; its value = max count,
  - series = the visit values if B is the largest run in >= 3 separate visits, else B's count at every event,
  - stages = plateau starts of the series (a new plateau when a value is >= 5% above the PREVIOUS value, as in
    phase_configs.plateaus) -> stage values P_B.
Events must be shape-change filtered (MACROSIM_PHASE_COMPACT=1 keeps the trace.c-style filter), otherwise a
smoothly growing counter yields events at every few % and every event looks like a new stage.
The block with the most stages (ties: the larger share of the tape at its stage starts) is the main block.
Label of its stage values (last 8 ratios, so a start-up transient does not count): clean-ratio-r (ratios within 1.5% of their median; non-integer simple
p/q, q <= 4 -> 'collatz-ratio'; also tried as a square / cube, '...^2' = block largest every 2nd stage), additive (constant differences within 5%), irregular, or few-stages (< 6).
For a non-integer p/q also: offsets P[i+1] - (p/q) P[i] for single-stage steps, grouped by P[i] mod q. Offsets
are exact only when the macro block size k equals the main block's period (otherwise counts are k-quantised).
Heuristic, finite window; NOT a proof. Usage: python3 stage_scan.py compact_events.jsonl > summary.jsonl
"""
import json, sys, statistics, collections, gzip
from fractions import Fraction

def period(b):
    for p in range(1, len(b) + 1):
        if len(b) % p == 0 and b == b[:p] * (len(b) // p):
            return p
    return len(b)

def parse_top(s):
    out = []
    for it in s.split():
        b, _, rest = it.partition("^")
        c, _, i = rest.partition("@")
        out.append((b, int(c), int(i)))
    return out

def label(P):
    if len(P) < 6:
        return "few-stages(%d)" % len(P), None
    R = [b / a for a, b in zip(P, P[1:]) if a > 0][-8:]
    med = statistics.median(R)
    spread = max(abs(r - med) / med for r in R)
    if spread <= 0.015 and med >= 1.05:
        for pw in (1, 2, 3):          # the main block may be the largest run only every 2nd / 3rd stage
            m = med ** (1 / pw)
            fr = Fraction(m).limit_denominator(4)
            if abs(m - float(fr)) <= 0.005 * m and fr > 1:
                tag = "" if pw == 1 else "^%d" % pw
                if fr.denominator > 1:
                    return "collatz-ratio-%s%s" % (fr, tag), (fr if pw == 1 else None)
                return "clean-x%s%s" % (fr, tag), None
        return "clean-ratio-%.3f" % med, None
    D = [b - a for a, b in zip(P, P[1:])][-8:]
    md = statistics.median(D)
    if md > 0 and all(abs(d - md) <= max(0.05 * md, 1) for d in D):
        return "additive(+%g)" % md, None
    return "irregular(ratios %.2f..%.2f)" % (min(R), max(R)), None

def analyse(d):
    ev = d["events"]
    res = {"id": d["id"], "machine": d["machine"], "k": d["k"], "steps": d["steps"], "status": d.get("status"), "n_events": len(ev)}
    if d.get("status"):
        res["label"] = "halted-or-stopped(status %s)" % d["status"]
        return res
    visits = collections.defaultdict(list)     # B -> [(t, value, W)] one per visit (max)
    raw = collections.defaultdict(list)        # B -> [(t, value, W)] every event where B is the largest run
    cur, best = None, None
    for t, side, st, W, nr, top in ev:
        tp = parse_top(top)
        if not tp:
            continue
        b, c, i = tp[0]
        raw[b].append((t, c, W))
        if b != cur:
            if cur is not None:
                visits[cur].append(best)
            cur, best = b, (t, c, W)
        elif c > best[1]:
            best = (t, c, W)
    if cur is not None:
        visits[cur].append(best)
    cands = []
    for b, vs in visits.items():
        # series: visit maxima if the block is the largest run in >= 3 separate visits, else every event's count
        ser = vs if len(vs) >= 3 else raw[b]
        P, PT, share = [], [], []
        prev = None
        for t, c, W in ser:
            if prev is None or c >= 1.05 * prev:
                P.append(c); PT.append(t); share.append(c * len(b) / max(W, 1))
            prev = c
        cands.append((len(P), statistics.median(share) if share else 0, b, P, PT))
    if not cands:
        res["label"] = "no-events"
        return res
    cands.sort(key=lambda x: (-x[0], -x[1]))
    n, sh, b, P, PT = cands[0]
    lab, fr = label(P)
    res.update({"main_block": b, "block_period": period(b), "exact": period(b) == len(b) or None, "tape_share": round(sh, 3),
                "n_stages": n, "stage_values": P[-40:], "stage_steps": PT[-40:], "label": lab,
                "ratios": [round(y / x, 4) for x, y in zip(P, P[1:]) if x][-20:],
                "other_blocks": [(c[2], c[0]) for c in cands[1:4]]})
    if fr is not None and fr.denominator > 1:
        q = fr.denominator
        offs = collections.defaultdict(list)
        for x, y in zip(P, P[1:]):
            if abs(y - fr * x) < abs(y - fr * fr * x):
                offs[x % q].append(str(y - fr * x))
        res["offsets_by_residue"] = {str(r): sorted(set(v), key=lambda s: Fraction(s)) for r, v in sorted(offs.items())}
    return res

def main():
    for fn in sys.argv[1:]:
        for line in (gzip.open(fn, "rt") if fn.endswith(".gz") else open(fn)):
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            print(json.dumps(analyse(d)))

if __name__ == "__main__":
    main()
