#!/usr/bin/env python3
"""s1-triage: streaming analysis of tools_s1/trace output (stdin) -> one summary JSON line per machine (stdout).

For each machine we look at consecutive sweep-end events with the same *shape* (token sequence with
exponents >= 4 abstracted, same side, same state) and record the exponent delta vectors between them.
A dominant delta with a negative and a positive part is a 'transfer rule' (one counter feeds another);
its ratio (sum of increases / sum of decreases, in exponent units and in cells) tells:
  ratio = 1          -> conservative transfer (bouncer/shift-like),
  ratio integer >= 2 -> multiplicative counter (exponential, usually 'provable'),
  ratio non-integer  -> division needed => residue case splits => Collatz-like candidate.
Also extracts 'macro configurations': exponent vectors at the start of each maximal run of the dominant rule.
Heuristic only.
"""
import json, sys, collections
from fractions import Fraction

BIG = 4
MAXMC = 300

def parse_tokens(s):
    toks = []
    for it in s.split(" "):
        if not it:
            continue
        b, _, c = it.partition("^")
        toks.append((b, int(c)))
    # merge adjacent identical blocks (compressor is greedy and may split)
    out = []
    for b, c in toks:
        if out and out[-1][0] == b:
            out[-1] = (b, out[-1][1] + c)
        else:
            out.append((b, c))
    return out

def shape_of(toks):
    return tuple((b, c if c < BIG else None) for b, c in toks)

def coarse_of(toks):
    """Coarse shape: sequence of rotation classes of big tokens; value = (segment length in cells, block length)
    where a segment = big token + following small 'glue' tokens. Cell counts are exact integers."""
    shape, vals = [], []
    cur = None
    for b, c in toks:
        if c >= BIG:
            rc = min(b[i:] + b[:i] for i in range(len(b)))
            if cur is not None:
                shape.append(cur[0]); vals.append((cur[1], cur[2]))
            cur = [rc, len(b) * c, len(b)]
        elif cur is not None:
            cur[1] += len(b) * c
    if cur is not None:
        shape.append(cur[0]); vals.append((cur[1], cur[2]))
    return tuple(shape), vals

def coarse_analysis(evs, P):
    C = []
    for (t, side, st, head, tok) in evs:
        sh, vals = coarse_of(parse_tokens(tok))
        C.append(((side, sh), vals))
    deltas = collections.Counter()
    for i in range(len(C)):
        for j in range(i + 1, min(len(C), i + 13)):
            if C[j][0] == C[i][0]:
                dv = tuple((b[0] - a[0], a[1]) for a, b in zip(C[i][1], C[j][1]))
                deltas[(C[i][0], dv, j - i)] += 1
                break
    loc = collections.Counter()
    for (shp, dv, gap), v in deltas.items():
        nz = tuple(x for x in dv if x[0] != 0)
        if nz:
            loc[(nz, gap)] += v
    res = {"coarse_top": [[[list(x) for x in k[0]], k[1], v] for k, v in loc.most_common(4)]}
    for (nz, gap), v in loc.most_common(6):
        if any(x[0] < 0 for x in nz) and any(x[0] > 0 for x in nz):
            pos = sum(Fraction(x[0], x[1]) for x in nz if x[0] > 0)
            neg = -sum(Fraction(x[0], x[1]) for x in nz if x[0] < 0)
            res["coarse_transfer"] = {"nz_delta_cells": [list(x) for x in nz], "gap": gap, "ratio_exp": str(pos / neg),
                                      "ratio_cells": str(Fraction(sum(x[0] for x in nz if x[0] > 0), -sum(x[0] for x in nz if x[0] < 0))),
                                      "count": v, "frac": round(v * gap / len(C), 3)}
            break
    # windowed rates: within runs of identical coarse shape, average per-segment cell change over W events
    W = 24
    ratios = []
    i = 0
    while i + W < len(C):
        if C[i + W][0] == C[i][0] and all(C[k][0] == C[i][0] for k in range(i, i + W + 1, 4)):
            a, b = C[i][1], C[i + W][1]
            du = [Fraction(y[0] - x[0], x[1]) for x, y in zip(a, b)]  # exponent units
            pos = sum(x for x in du if x > 0)
            neg = -sum(x for x in du if x < 0)
            if pos > 0 and neg > 0:
                ratios.append(pos / neg)
            i += W
        else:
            i += 1
    if len(ratios) >= 5:
        ratios.sort()
        med = ratios[len(ratios) // 2]
        lo, hi = ratios[len(ratios) // 5], ratios[(4 * len(ratios)) // 5]
        approx = Fraction(med).limit_denominator(6)
        res["windowed_ratio"] = {"median": round(float(med), 4), "p20": round(float(lo), 4), "p80": round(float(hi), 4),
                                 "n_windows": len(ratios), "approx": str(approx),
                                 "stable": float(hi - lo) <= 0.05 * float(med) and abs(float(med - approx)) <= 0.02 * float(med)}
    add = [(k, v) for k, v in loc.most_common(6) if all(x[0] > 0 for x in k[0])]
    if add:
        (nz, gap), v = add[0]
        res["coarse_additive"] = {"nz_delta_cells": [list(x) for x in nz], "gap": gap, "count": v, "frac": round(v * gap / len(C), 3)}
    return res

def analyze(d):
    evs = d["events"]
    res = {"id": d["id"], "machine": d["machine"], "n_events": len(evs), "steps": d["steps"]}
    if len(evs) < 20:
        res["label"] = "few-events"
        return res
    P = []
    for t, side, st, head, tok in evs:
        toks = parse_tokens(tok)
        sh = (side, st, shape_of(toks))
        exps = tuple(c for b, c in toks if c >= BIG)
        lens = tuple(len(b) for b, c in toks if c >= BIG)
        P.append((t, sh, exps, lens))
    shapes = collections.Counter(p[1] for p in P)
    res["n_shapes"] = len(shapes)
    res["top_shape_frac"] = round(shapes.most_common(1)[0][1] / len(P), 3)
    deltas = collections.Counter()
    lens_of = {}
    matched = 0
    nxt = {}
    for i in range(len(P)):
        for j in range(i + 1, min(len(P), i + 7)):
            if P[j][1] == P[i][1]:
                dv = tuple(b - a for a, b in zip(P[i][2], P[j][2]))
                key = (P[i][1], dv, j - i)
                deltas[key] += 1
                lens_of[key] = P[i][3]
                nxt[i] = (j, key)
                matched += 1
                break
    res["pair_match_frac"] = round(matched / len(P), 3)
    # shape-agnostic local transfer: pattern of nonzero deltas (in tape order) over all matched pairs
    loc = collections.Counter()
    for (shp, dv, gap), v in deltas.items():
        nz = tuple(x for x in dv if x != 0)
        if nz:
            loc[nz] += v
    lt = None
    for nz, v in loc.most_common(5):
        if any(x < 0 for x in nz) and any(x > 0 for x in nz):
            lt = (nz, v)
            break
    if lt:
        nz, v = lt
        pos = sum(x for x in nz if x > 0)
        neg = -sum(x for x in nz if x < 0)
        res["local_transfer"] = {"nz_delta": list(nz), "ratio_exp": str(Fraction(pos, neg)), "count": v,
                                 "frac": round(v / len(P), 3)}
    res["top_local"] = [[list(k), v] for k, v in loc.most_common(4)]
    top = deltas.most_common(6)
    res["top_deltas"] = [{"delta": list(k[1]), "gap": k[2], "count": v, "nblocks": len(k[1]),
                          "shape": " ".join(b + ("^n" if c is None else "^%d" % c) for b, c in k[0][2])[:200],
                          "side": k[0][0], "state": "ABCDEF"[k[0][1]]} for k, v in top]
    # dominant transfer rule
    label = "irregular"
    best = None
    for k, v in top:
        dv = k[1]
        if any(x < 0 for x in dv) and any(x > 0 for x in dv):
            best = (k, v)
            break
    additive = None
    for k, v in top:
        dv = k[1]
        if all(x >= 0 for x in dv) and any(x > 0 for x in dv):
            additive = (k, v)
            break
    cover = sum(v for k, v in top) / max(len(P), 1)
    res["top6_cover"] = round(cover, 3)
    if best:
        k, v = best
        dv = k[1]
        L = lens_of[k]
        pos = sum(x for x in dv if x > 0)
        neg = -sum(x for x in dv if x < 0)
        posc = sum(x * l for x, l in zip(dv, L) if x > 0)
        negc = -sum(x * l for x, l in zip(dv, L) if x < 0)
        r = Fraction(pos, neg)
        rc = Fraction(posc, negc)
        res["transfer"] = {"delta": list(dv), "block_lens": list(L), "ratio_exp": str(r), "ratio_cells": str(rc),
                           "count": v, "frac": round(v / len(P), 3)}
        if r == 1:
            label = "transfer-1:1"
        elif r.denominator == 1:
            label = "transfer-x%d" % r.numerator
        else:
            label = "transfer-%s(non-integer)" % r
        if v / len(P) < 0.1:
            label += "?weak"
    elif additive and additive[1] / len(P) > 0.2:
        label = "additive(+%s per %d events)" % (",".join(str(x) for x in additive[0][1]), additive[0][2])
    res["label"] = label
    res.update(coarse_analysis(evs, P))
    # macro configurations: starts of maximal runs of the dominant transfer key
    if best:
        k = best[0]
        starts = []
        i = 0
        inrun = set()
        for i in range(len(P)):
            if i in nxt and nxt[i][1] == k:
                if i not in inrun:
                    starts.append(i)
                j = nxt[i][0]
                inrun.add(j)
        res["n_runs_of_rule"] = len(starts)
        res["macro_configs"] = [[P[i][0], list(P[i][2])] for i in starts[-MAXMC:]]
        # run lengths (number of applications) for last runs
        lens = []
        for s0 in starts[-MAXMC:]:
            n, i = 0, s0
            while i in nxt and nxt[i][1] == k:
                n += 1
                i = nxt[i][0]
            lens.append(n)
        res["run_lengths"] = lens
    return res

def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        print(json.dumps(analyze(d)))
        sys.stdout.flush()

if __name__ == "__main__":
    main()
