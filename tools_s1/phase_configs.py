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

def main():
    cl = json.load(open(sys.argv[1]))["machines"]
    for line in open(sys.argv[2]):
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        ev = d["events"]
        keys = collections.defaultdict(list)
        for t, side, st, head, tok in ev:
            toks = parse_tokens(tok)
            shape = tuple((b, c if c < BIG else None) for b, c in toks)
            exps = [len(b) * c for b, c in toks if c >= BIG]
            keys[(side, st, shape)].append([t, exps])
        ranked = sorted(keys.items(), key=lambda kv: -len(kv[1]))
        dyn = (cl.get(d["machine"], {}).get("features") or {}).get("dynamics") or {}
        out = {"id": d["id"], "machine": d["machine"], "n_events": len(ev), "steps": d["steps"], "n_keys": len(keys),
               "transfer": dyn.get("transfer")}
        if ranked:
            (side, st, shape), mc = ranked[0]
            out["main_key"] = {"side": side, "state": "ABCDEF"[st], "shape": " ".join(b + ("^n" if c is None else "^%d" % c) for b, c in shape)[:300],
                               "n": len(mc)}
            out["macro_configs"] = mc
            tot = [sum(v) for t, v in mc]
            r = [round(b / a, 4) for a, b in zip(tot, tot[1:]) if a > 0]
            out["totals"] = tot[-40:]
            out["total_ratios"] = r[-40:]
            out["other_keys"] = [{"side": k[0], "state": "ABCDEF"[k[1]], "n": len(v),
                                  "shape": " ".join(b + ("^n" if c is None else "^%d" % c) for b, c in k[2])[:200]} for k, v in ranked[1:6]]
        print(json.dumps(out))

if __name__ == "__main__":
    main()
