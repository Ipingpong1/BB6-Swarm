#!/usr/bin/env python3
"""s1-triage: stage growth from compact macrosim phase events (MACROSIM_PHASE_COMPACT=1), without shape keys.

Events: shape-change filtered sweep ends (macrosim.c phase_event), each [steps, side, state, W, nruns, top3] with
top3 = the 3 largest merged runs "blk^cnt@index". For every block B that is ever the largest run (by default blocks are compared by the rotation class of their
minimal period, so '0101' / '1010' or '011111011111' / '111110111110' count as one — and, separately, as raw
k-blocks; the candidate with the most stages wins, field `blocking`; STAGE_SCAN_RAW_BLOCKS=1: raw only):
  - a B-visit = a maximal stretch of consecutive events in which B is the largest run; its value = max count
    (the visit still running at the end of the window is incomplete and not used),
  - series = the visit values if B is the largest run in >= 3 separate visits, else B's count at every event,
  - stages = plateau starts of the series (a new plateau when a value is >= 5% above the PREVIOUS value, as in
    phase_configs.plateaus) -> stage values P_B.
The events must be shape-change filtered (otherwise a smoothly growing counter yields an event every few % and
every event looks like a new stage). Main block = the B with the most stages (ties: larger share of the tape).
Label from the last 8 stage ratios (so a start-up transient does not count; a single stage value below its
predecessor among the last 10 is treated as a split stage and removed, marked '[1 split stage removed]'):
  collatz-ratio-p/q  ratios within 1.5% of their median, median within 0.5% of a non-integer p/q, q <= 4
                     ('^2' / '^3': the block is the largest run only every 2nd / 3rd stage),
  clean-xK / clean-ratio-r   the same with an integer / no simple ratio,
  additive(+c)       constant differences (5%),
  bounded(..)        last 8 stage values within 10% (a count that drains and refills; no stage growth),
  irregular(..), few-stages(n < 6), smooth (<= 2 stages although >= 200 events: no jumps at all).
`last_event_step` < `steps` means the event cap (MACROSIM_PHASE_MAXEV) ended the window early.
For a non-integer p/q also the offsets P[i+1] - (p/q) P[i] (single-stage steps) by P[i] mod q; meaningful only
when the macro block size equals the main block's period (`exact`), otherwise counts are k-quantised.
Heuristic, finite window; NOT a proof. Usage: python3 stage_scan.py compact_events.jsonl[.gz] ... > summary.jsonl
"""
import json, sys, statistics, collections, gzip, os

CANON = os.environ.get("STAGE_SCAN_RAW_BLOCKS") is None   # default: compare blocks by rotation class
from fractions import Fraction

def period(b):
    for p in range(1, len(b) + 1):
        if len(b) % p == 0 and b == b[:p] * (len(b) // p):
            return p
    return len(b)

def canon(b):
    """Rotation class of the block's minimal period: '0101' and '1010' -> '01', '011111011111' and
    '111110111110' -> '011111' (the same periodic content at a different phase / block alignment)."""
    p = period(b)
    w = b[:p]
    return min(w[i:] + w[:i] for i in range(p))

def parse_top(s):
    out = []
    for it in s.split():
        b, _, rest = it.partition("^")
        c, _, i = rest.partition("@")
        out.append((b, int(c), int(i)))
    return out

def label(P, fix_split=True):
    if len(P) < 6:
        return "few-stages(%d)" % len(P), None
    # one isolated split stage (the largest run briefly splits: a value below its predecessor, e.g. 123029's
    # 0.0668 x 18.66 = 1.246) is removed before labelling; two or more drops are left alone (drain / refill)
    tail = P[-10:]
    drops = [i for i in range(1, len(tail)) if tail[i] < tail[i - 1]]
    if fix_split and len(drops) == 1 and len(P) >= 7:
        j = len(P) - len(tail) + drops[0]
        lab, fr = label(P[:j] + P[j + 1:], fix_split=False)
        return lab + "[1 split stage removed]", fr
    last = P[-8:]
    if min(last) > 0 and max(last) / min(last) < 1.10:
        return "bounded(stage values %d..%d)" % (min(last), max(last)), None    # drains and refills; no stage growth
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
    cands = []
    for blocking in (("canonical", "raw") if CANON else ("raw",)):
        visits = collections.defaultdict(list)     # B -> [(t, value, W)] one per COMPLETE visit (max)
        raw = collections.defaultdict(list)        # B -> [(t, value, W)] every event where B is the largest run
        cur, best = None, None
        for t, side, st, W, nr, top in ev:
            tp = parse_top(top)
            if not tp:
                continue
            b, c, i = tp[0]
            if blocking == "canonical":
                b = canon(b)
            raw[b].append((t, c, W))
            if b != cur:
                if cur is not None:
                    visits[cur].append(best)
                cur, best = b, (t, c, W)
            elif c > best[1]:
                best = (t, c, W)
        # the visit still running when the window ends is incomplete (its max not reached yet): not used
        for b, vs in visits.items():
            # series: visit maxima if the block is the largest run in >= 3 separate visits, else every event's count
            ser = vs if len(vs) >= 3 else raw[b]
            P, PT, share = [], [], []
            prev = None
            for t, c, W in ser:
                if prev is None or c >= 1.05 * prev:
                    P.append(c); PT.append(t); share.append(c * d["k"] / max(W, 1))
                prev = c
            cands.append((len(P), statistics.median(share) if share else 0, b, P, PT, blocking))
        if cur is not None and cur not in visits:      # a block that was the largest run throughout: one long visit
            P, PT, share, prev = [], [], [], None
            for t, c, W in raw[cur]:
                if prev is None or c >= 1.05 * prev:
                    P.append(c); PT.append(t); share.append(c * d["k"] / max(W, 1))
                prev = c
            cands.append((len(P), statistics.median(share) if share else 0, cur, P, PT, blocking))
    if not cands:
        res["label"] = "no-events"
        return res
    cands.sort(key=lambda x: (-x[0], -x[1], x[5] != "canonical"))
    n, sh, b, P, PT, blocking = cands[0]
    lab, fr = label(P)
    if lab.startswith("few-stages") and n <= 2 and len(ev) >= 200:
        lab = "smooth(no stage jumps in %d events)" % len(ev)      # the largest run grows/shrinks gradually
    res["last_event_step"] = ev[-1][0] if ev else None           # < steps when the event cap was hit
    res["blocking"] = blocking
    res.update({"main_block": b, "block_period": period(b), "exact": period(b) == d["k"] or None, "tape_share": round(sh, 3),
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
                # truncated output (run killed by a timeout): keep the complete events
                i = line.rfind('"]')
                if i < 0:
                    continue
                try:
                    d = json.loads(line[:i + 2] + "]}")
                except json.JSONDecodeError:
                    continue
                d["steps"] = d["events"][-1][0] if d["events"] else 0
                d["truncated"] = True
            r = analyse(d)
            if d.get("truncated"):
                r["truncated"] = True
            print(json.dumps(r))

if __name__ == "__main__":
    main()
