#!/usr/bin/env python3
"""s1-triage: macro configurations from shape-change traces (tools_s1/trace.c with TRACE_SHAPECHANGE=1).

Each event of such a trace is the first sweep-end event of a new 'shape' (tokens with exponents >= 4
abstracted) on its side, i.e. the start of a run of some sweep rule. For every (side, state, shape) key
with >= 8 events we output the exponent vectors (cells per big token) of its events; the key with the most
events is reported first. Output lines are compatible with macro_fit.py (field macro_configs), plus
stage statistics: totals = sum of big-token cells per event of the main key, and ratios of successive totals.
coord_rules: robust per-coordinate rules x' = a*x + b (per residue class of x mod q for a = p/q);
phase_class: phase-collatz / phase-clean / phase-irregular / phase-unknown (see phase_class()).
Usage: python3 phase_configs.py analysis/clusters.json trace.jsonl > phase.jsonl
"""
import json, sys, collections, math
from fractions import Fraction

# candidate slopes for per-coordinate rules x' = a*x + b
SLOPES = sorted({Fraction(p, q) for q in (1, 2, 3, 4) for p in range(1, 13) if Fraction(p, q) <= 8})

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

def coord_rules(mc, minx=8, mincov=0.6, maxpairs=400, maxcoords=12):
    """Robust per-coordinate rule detection on successive macro configurations: for each coordinate j and
    slope a = p/q, collect q*x'_j - p*x_j (= q*b) over pairs with x_j >= minx; a rule holds if the most
    common b (one residue class) or the two most common b (two classes, for non-integer a) cover >= mincov
    of the pairs. Resets between stages are outliers and only lower the coverage. Uses the last maxpairs
    pairs and the maxcoords coordinates with the largest final values. Returns the best rule per coordinate."""
    vecs = [v for t, v in mc][-(maxpairs + 1):]
    n = min((len(v) for v in vecs), default=0)
    if n == 0:
        return []
    coords = sorted(range(n), key=lambda j: -vecs[-1][j])[:maxcoords]
    out = []
    for j in sorted(coords):
        pairs = [(a[j], b[j]) for a, b in zip(vecs, vecs[1:]) if a[j] >= minx]
        if len(pairs) < 4:
            continue
        best = None
        if len({x for x, y in pairs}) < 3:
            out.append({"coord": j, "a": "const", "b": [], "classes": 0, "coverage": 1.0, "pairs": len(pairs)})
            continue
        for a in SLOPES:
            p_, q_ = a.numerator, a.denominator
            # per residue class of x mod q: the most common q*b; a genuine residue split for non-integer a
            byres = collections.defaultdict(collections.Counter)
            for x, y in pairs:
                byres[x % q_][q_ * y - p_ * x] += 1
            if q_ > 1 and len(pairs) < 4 * q_:
                continue
            hit, bs, good = 0, [], {}
            for r in sorted(byres):
                b, c = byres[r].most_common(1)[0]
                if c >= 3:              # a residue class only counts if >= 3 pairs share its offset
                    hit += c
                    good[r] = b
                    bs.append("x≡%d: %s" % (r, Fraction(b, q_)) if q_ > 1 else str(Fraction(b, q_)))
            cov = hit / len(pairs)
            # distinct x among covered pairs (rules on 1-2 values are meaningless)
            xs = {x for x, y in pairs if good.get(x % q_) == q_ * y - p_ * x}
            if cov >= mincov and len(xs) >= 3 and (best is None or cov > best["coverage"] + 1e-9):
                best = {"coord": j, "a": str(a), "b": bs, "classes": len(good), "coverage": round(cov, 3), "pairs": len(pairs)}
        if best:
            out.append(best)
    return out

def rule_label(rules):
    """Summarise coordinate rules: the coordinate with the largest slope decides."""
    rules = [r for r in rules if r["a"] != "const"]
    if not rules:
        return "no-simple-rule"
    r = max(rules, key=lambda r: (Fraction(r["a"]), r["coverage"]))
    a = Fraction(r["a"])
    if a == 1:
        return "additive-rules"
    if a.denominator == 1:
        return "rule-x%d" % a.numerator
    return "rule-%s" % a

def phase_class(stage, rule, spread=None):
    """phase-collatz: stage totals grow by a constant NON-integer simple ratio p/q (q <= 4, within 1%);
    phase-clean: constant integer ratio / constant increment of the totals, or an integer-slope (>= 2) rule on
    a coordinate; phase-unknown: too few stages, or the window is one running countdown; phase-irregular: otherwise."""
    lab = (stage or "").split(":")[-1]
    if lab.startswith("clean-ratio-"):
        r = float(lab[len("clean-ratio-"):])
        fr = Fraction(r).limit_denominator(4)
        # strict: stable to 1.5% and within 0.5% of a simple non-integer fraction
        if fr.denominator > 1 and abs(r - float(fr)) <= 0.005 * r and (spread is None or spread <= 0.015):
            return "phase-collatz", str(fr)
    if lab.startswith(("clean-x", "additive")) or (rule or "").startswith("rule-x"):
        return "phase-clean", None
    if lab.startswith(("few-stages", "few-phases", "countdown-run")) or not lab:
        return "phase-unknown", None
    return "phase-irregular", None

def plateaus(tot, jump=1.05):
    """Group successive totals into plateaus (ratio to the previous total < jump); return plateau start totals."""
    P = []
    for i, x in enumerate(tot):
        if i == 0 or (tot[i - 1] > 0 and x / tot[i - 1] >= jump):
            P.append(x)
    return P

def countdown_in_window(mc, w=8):
    """True if some coordinate strictly decreases at every step over the last w macro configurations: the configs
    are then successive steps of ONE countdown (a rule run), not stages, and a constant difference of the totals is
    just the net gain of that rule (e.g. 149506: x0 -20, x1 +28 per step = its 7/5 transfer), not stage growth."""
    tail = [v for t, v in mc[-w:]]
    if len(tail) < 3 or len({len(v) for v in tail}) != 1:
        return False
    # strictly decreasing at every step, or (slower countdown) never increasing and smaller at the end
    return any(all(b[j] <= a[j] for a, b in zip(tail, tail[1:])) and tail[-1][j] < tail[0][j] for j in range(len(tail[0])))

def stage_label(tot, mc=None):
    """Label the main-key totals; if they come in plateaus (several runs per stage), label the plateau starts.
    A raw 'additive' label is not accepted while a countdown is running in the window (see countdown_in_window)."""
    P = plateaus(tot)
    raw = _label(tot)
    if raw.startswith("additive") and mc is not None and countdown_in_window(mc):
        raw = "countdown-run(%s)" % raw[len("additive"):]
    elif raw.startswith("additive") and len(tot) < 8:
        raw = "few-phases"                 # an additive claim on raw totals needs a full 8-config window
    if raw.startswith(("clean", "additive")):
        return raw, P
    if len(P) < 0.7 * len(tot):          # several events per stage: label the stage (plateau) starts
        if len(P) >= 5:
            return "plateaus:" + _label(P), P
        return "few-stages(%d)" % len(P), P
    return raw, P

LAST = {}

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
    if md > 0 and all(abs(x - md) <= max(0.05 * md, 1) for x in dif):     # was 0.05 md + 2: too loose for small md
        return "additive(+%d)" % md
    base = min(r)
    if spread > 0.05 and base > 1.05:
        # missed stage boundaries merge stages: accept ratios that are integer powers of the base ratio
        ks = [round(math.log(x) / math.log(base)) for x in r]
        if all(k >= 1 and abs(x - base ** k) <= 0.01 * x for x, k in zip(r, ks)) and sum(1 for k in ks if k == 1) * 2 >= len(ks):
            k1 = [x for x, k in zip(r, ks) if k == 1]
            med = sorted(k1)[len(k1) // 2]
            spread = (max(k1) - min(k1)) / med
    LAST["spread"], LAST["median"] = spread, med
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
            out["coord_rules"] = coord_rules(mc)
            out["rule_label"] = rule_label(out["coord_rules"])
            LAST.clear()
            out["stage_label"], P = stage_label(tot, mc)
            out["stage_spread"] = round(LAST["spread"], 4) if "spread" in LAST else None
            out["phase_class"], out["phase_ratio"] = phase_class(out["stage_label"], out["rule_label"], out["stage_spread"])
            out["plateau_totals"] = P[-20:]
            out["plateau_ratios"] = [round(b / a, 4) for a, b in zip(P, P[1:]) if a > 0][-20:]
            out["other_keys"] = [{"side": k[0], "state": "ABCDEF"[k[1]] if k[1] >= 0 else "*", "n": len(v),
                                  "shape": " ".join(b + ("^n" if c is None else "^%d" % c) for b, c in k[2])[:200]} for k, v in ranked[1:6]]
        if out.get("macro_configs"):
            out["n_macro_configs"] = len(out["macro_configs"])
            out["macro_configs"] = out["macro_configs"][-30:]   # rules above use all of them
            if max(len(v) for t, v in out["macro_configs"]) > 40:
                out["macro_configs"], out["macro_configs_omitted"] = None, "more than 40 coordinates"
        print(json.dumps(out))

if __name__ == "__main__":
    main()
