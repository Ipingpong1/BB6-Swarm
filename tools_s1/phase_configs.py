#!/usr/bin/env python3
"""s1-triage: macro configurations from shape-change traces (tools_s1/trace.c with TRACE_SHAPECHANGE=1).

Each event of such a trace is the first sweep-end event of a new 'shape' (tokens with exponents >= 4
abstracted) on its side, i.e. the start of a run of some sweep rule. For every (side, state, shape) key
with >= 8 events we output the exponent vectors (cells per big token) of its events; the key with the most
events is reported first. Output lines are compatible with macro_fit.py (field macro_configs), plus
stage statistics: totals = sum of big-token cells per event of the main key, and ratios of successive totals.
Usage: python3 phase_configs.py analysis/clusters.json trace.jsonl > phase.jsonl
"""
import json, sys, collections, math

BIG = 4

def parse_tokens(s):
    out = []
    for it in s.split(" "):
        if not it:
            continue
        b, _, c = it.partition("^")
        c = int(c)
        if out and out[-1][0] == b:
            out[-1][1] += c
        else:
            out.append([b, c])
    return out

def plateaus(tot, jump=1.05):
    """Group successive totals into plateaus (ratio to the previous total < jump); return plateau start totals."""
    P = []
    for i, x in enumerate(tot):
        if i == 0 or (tot[i - 1] > 0 and x / tot[i - 1] >= jump):
            P.append(x)
    return P

def stage_label(tot):
    """Label the main-key totals; if they come in plateaus (several runs per stage), label the plateau starts."""
    P = plateaus(tot)
    raw = _label(tot)
    if raw.startswith(("clean", "additive")):
        return raw, P
    if len(P) < 0.7 * len(tot):          # several events per stage: label the stage (plateau) starts
        if len(P) >= 5:
            return "plateaus:" + _label(P), P
        return "few-stages(%d)" % len(P), P
    return raw, P

def _label(tot):
    """Label the growth of the main-key totals: clean-xK (constant integer ratio), clean-ratio-r (constant
    non-integer ratio), additive(+c) (constant difference), slow-drift (ratios ~1), irregular, or few-phases."""
    if len(tot) < 5:
        return "few-phases"
    tail = tot[-8:]
    r = [b / a for a, b in zip(tail, tail[1:]) if a > 0]
    dif = [b - a for a, b in zip(tail, tail[1:])]
    if not r:
        return "few-phases"
    med = sorted(r)[len(r) // 2]
    spread = (max(r) - min(r)) / med
    md = sorted(dif)[len(dif) // 2]
    if md > 0 and all(abs(x - md) <= 0.05 * md + 2 for x in dif):
        return "additive(+%d)" % md
    if spread <= 0.05:
        k = round(med)
        if k >= 2 and abs(med - k) <= 0.03 * med:
            return "clean-x%d" % k
        if med > 1.05:
            return "clean-ratio-%.3f" % med
        return "slow-drift"
    return "irregular(ratios %.2f..%.2f)" % (min(r), max(r))

def main():
    cl = json.load(open(sys.argv[1]))["machines"]
    for line in open(sys.argv[2]):
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        ev = d["events"]
        keys = collections.defaultdict(list)
        ckeys = collections.defaultdict(list)
        for t, side, st, head, tok in ev:
            toks = parse_tokens(tok)
            shape = tuple((b, c if c < BIG else None) for b, c in toks)
            exps = [len(b) * c for b, c in toks if c >= BIG]
            keys[(side, st, shape)].append([t, exps])
            # coarse key: side + rotation classes of the big tokens only (small glue tokens ignored)
            coarse = tuple((min(b[i:] + b[:i] for i in range(len(b))), None) for b, c in toks if c >= BIG)
            ckeys[(side, -1, coarse)].append([t, exps])
        ranked = sorted(keys.items(), key=lambda kv: -len(kv[1]))
        cranked = sorted(ckeys.items(), key=lambda kv: -len(kv[1]))
        key_type = "exact"
        if ranked and cranked and len(ranked[0][1]) < 8 and len(cranked[0][1]) > len(ranked[0][1]):
            ranked, key_type = cranked, "coarse"
        dyn = (cl.get(d["machine"], {}).get("features") or {}).get("dynamics") or {}
        out = {"id": d["id"], "machine": d["machine"], "n_events": len(ev), "steps": d["steps"], "n_keys": len(keys),
               "transfer": dyn.get("transfer")}
        if ranked:
            (side, st, shape), mc = ranked[0]
            out["main_key"] = {"type": key_type, "side": side, "state": "ABCDEF"[st] if st >= 0 else "*", "shape": " ".join(b + ("^n" if c is None else "^%d" % c) for b, c in shape)[:300],
                               "n": len(mc)}
            out["macro_configs"] = mc
            tot = [sum(v) for t, v in mc]
            r = [round(b / a, 4) for a, b in zip(tot, tot[1:]) if a > 0]
            out["totals"] = tot[-40:]
            out["total_ratios"] = r[-40:]
            out["stage_label"], P = stage_label(tot)
            out["plateau_totals"] = P[-20:]
            out["plateau_ratios"] = [round(b / a, 4) for a, b in zip(P, P[1:]) if a > 0][-20:]
            out["other_keys"] = [{"side": k[0], "state": "ABCDEF"[k[1]] if k[1] >= 0 else "*", "n": len(v),
                                  "shape": " ".join(b + ("^n" if c is None else "^%d" % c) for b, c in k[2])[:200]} for k, v in ranked[1:6]]
        print(json.dumps(out))

if __name__ == "__main__":
    main()
