#!/usr/bin/env python3
"""s1-triage: cluster machines from features_raw.json and write analysis/clusters.json + analysis/clusters.md.
Usage: python3 report.py <features_raw.json> <analysis_dir> <holdout.txt> <max_log2_steps>
Heuristic triage only. Cluster hypotheses are informal guesses, not claims.
"""
import json, sys, collections, math

GROWTH_TXT = {
    "LIN": "tape width grows ~linearly in time (alpha > 0.8)",
    "P0.7": "tape width grows like t^0.6-0.8",
    "SQRT": "tape width grows like t^0.5 (quadratic time per width, i.e. one sweep per unit of growth)",
    "CBRT": "tape width grows like t^(1/3) (cubic time: ~w^2 work per unit of growth)",
    "SLOWPOW": "tape width grows like t^0.15-0.28",
    "LOG": "tape width grows ~ c*log(t) (exponential time per unit of growth; binary-counter-like)",
    "LOGB": "tape width ~ log(t) on average but with irregular bursts (some doublings of t add many cells, others few)",
    "SUBLOG": "tape width grows slower than a clean power law and not cleanly logarithmic (irregular / very slow)",
    "BOUNDED?": "no tape growth over the last checkpoints",
}

DYN_TXT = {
    "collatz-like": "Sweep-level dynamics: a dominant transfer rule with a NON-INTEGER ratio p/q (one block loses q units per sweep while another gains p), so each macro step needs residue cases mod q -> Collatz-like. Treat as Cryptid candidates unless the residue structure is trivial.",
    "multiplicative": "Sweep-level dynamics: transfer rule with an integer ratio k>=2 (one block is converted into k times as many units of another): exponential-counter-like; often amenable to an accelerated rule system with an inductive invariant.",
    "conservative": "Sweep-level dynamics: units move 1:1 from one block to another (a block is shifted/copied across the tape); bouncer/shift-like at the sweep level, interesting behaviour is in what happens when a block is exhausted.",
    "additive": "Sweep-level dynamics: each sweep adds a constant to some exponents with no block shrinking (bouncer-like). If the shape is stable these should be within reach of bouncer-style deciders with longer macro blocks / more segments.",
    "irregular-dyn": "Sweep-level dynamics: no dominant repeated rule between sweep-end configurations (counter-like or chaotic at the sweep level).",
    "weak-transfer": "Sweep-level dynamics: a transfer rule exists but explains <10% of sweep-end events (mixed behaviour).",
    "untraced": "",
    "*": "Mixed sweep-level dynamics (cluster merged across dynamics labels).",
}

def exp_regularity(exps):
    """Group big exponents (>=16) into near-equal classes (+-3 or +-2%). Return (#big, #classes)."""
    big = sorted(e for e in exps if e >= 16)
    if not big:
        return 0, 0
    classes = 1
    for a, b in zip(big, big[1:]):
        if b - a > max(3, 0.02 * a):
            classes += 1
    return len(big), classes

def subkind(f):
    """Finer structural descriptor used inside growth/side groups."""
    exps = f.get("big_exps") or []
    nbig, ncls = exp_regularity(exps)
    f["n_big_exps"] = nbig
    f["n_exp_classes"] = ncls
    if f.get("literal_frac") is None:
        return "huge-tape"
    if f["literal_frac"] > 0.25:
        return "irregular"
    if nbig <= 1:
        return "one-big-block"
    if ncls == 1:
        return "regular-exponents"
    if ncls <= 4:
        return "few-counters"
    return "many-irregular-exponents"

def dyn_features(r):
    """Derive dynamics label + macro growth from a trace_analyze summary."""
    out = {"trace_label": r.get("label"), "transfer": r.get("transfer"), "top_deltas": (r.get("top_deltas") or [])[:3],
           "trace_events": r.get("n_events"), "trace_shapes": r.get("n_shapes")}
    lab = r.get("label") or "none"
    if "non-integer" in lab and "weak" not in lab:
        dyn = "collatz-like"
    elif lab.startswith("transfer-x") and "weak" not in lab:
        dyn = "multiplicative"
    elif lab.startswith("transfer-1:1") and "weak" not in lab:
        dyn = "conservative"
    elif lab.startswith("additive"):
        dyn = "additive"
    elif "weak" in lab:
        dyn = "weak-transfer"
    else:
        dyn = "irregular-dyn"
    out["dyn"] = dyn
    mc = r.get("macro_configs") or []
    if len(mc) >= 3:
        ratios, drifts = [], []
        for (t0, a), (t1, b) in zip(mc, mc[1:]):
            if len(a) == len(b) and a:
                i = max(range(len(a)), key=lambda k: a[k])
                if a[i] > 0:
                    ratios.append(b[i] / a[i])
                drifts.append([y - x for x, y in zip(a, b)])
        if ratios:
            ratios.sort()
            out["macro_growth"] = round(ratios[len(ratios) // 2], 4)
        out["macro_configs_tail"] = mc[-5:]
        if drifts:
            n = len(drifts[0])
            out["macro_drift_mean"] = [round(sum(d[k] for d in drifts if len(d) == n) / len(drifts), 2) for k in range(n)]
    out["run_lengths"] = r.get("run_lengths")
    return out

def main():
    feats = json.load(open(sys.argv[1]))
    trace = {}
    if len(sys.argv) > 5:
        for fn in sys.argv[5:]:
            for line in open(fn):
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                trace[r["machine"]] = dyn_features(r)
    for m, f in feats.items():
        f["dynf"] = trace.get(m, {"dyn": "untraced"})
    adir = sys.argv[2]
    hold = [l.split() for l in open(sys.argv[3]) if l.strip()]
    logmax = int(sys.argv[4])
    idx = {m: i for i, (_, m) in enumerate(hold)}
    for m, f in feats.items():
        f["sub"] = subkind(f)
        side = f.get("side", "?")
        g = f.get("gbin", "?")
        f["ckey"] = "%s|%s|%s|%s" % (g, side, f["sub"], f["dynf"]["dyn"])
    # merge small clusters: drop dyn, then side/struct
    cnt = collections.Counter(f["ckey"] for f in feats.values())
    for f in feats.values():
        if cnt[f["ckey"]] < 4:
            f["ckey"] = "%s|%s|%s|*" % (f["gbin"], f["side"], f["sub"])
    cnt = collections.Counter(f["ckey"] for f in feats.values())
    for f in feats.values():
        if cnt[f["ckey"]] < 4:
            f["ckey"] = "%s|%s|misc|*" % (f["gbin"], f["side"])
    cnt = collections.Counter(f["ckey"] for f in feats.values())
    for f in feats.values():
        if cnt[f["ckey"]] < 4:
            f["ckey"] = "%s|*|misc|*" % f["gbin"]
    cnt = collections.Counter(f["ckey"] for f in feats.values())
    order = sorted(cnt, key=lambda k: (-cnt[k], k))
    cid = {k: "C%02d" % (i + 1) for i, k in enumerate(order)}

    # behavioural duplicates: identical width trajectory + identical final tape
    sig = collections.defaultdict(list)
    for m, f in feats.items():
        s = (tuple(f.get("dw_per_doubling", [])), f.get("final_width"), f.get("final_hash"), f.get("left_ext"), f.get("right_ext"))
        sig[s].append(m)
    dup_groups = [sorted(v, key=lambda m: idx.get(m, 0)) for v in sig.values() if len(v) > 1]

    cluster_flags = {}
    for k in order:
        mem = [f for f in feats.values() if f["ckey"] == k]
        known = [f for f in mem if f.get("cryptid_flag", "") and f["cryptid_flag"].startswith("KNOWN")]
        coll = [f for f in mem if f["dynf"]["dyn"] == "collatz-like"]
        if known or len(coll) >= 0.5 * len(mem):
            cluster_flags[k] = "CRYPTID-LIKE cluster: %d/%d members Collatz-like at sweep level%s." % (
                len(coll), len(mem), (", contains known Cryptid(s) " + ", ".join(f["id"] for f in known)) if known else "")
    for f in feats.values():
        if f["dynf"]["dyn"] == "collatz-like" and not f.get("cryptid_flag"):
            tr = f["dynf"].get("transfer") or {}
            f["cryptid_flag"] = "COLLATZ-LIKE (behavioural): sweep transfer ratio %s, delta %s" % (tr.get("ratio_exp"), tr.get("delta"))
    def tags_of(f):
        t = []
        g = f.get("gbin")
        t.append({"LIN": "linear-growth", "P0.7": "super-sqrt-growth", "SQRT": "sqrt-growth", "CBRT": "cbrt-growth",
                  "SLOWPOW": "slow-power-growth", "LOG": "log-growth(exponential-time)", "LOGB": "bursty-log-growth(exponential-time)", "SUBLOG": "sub-log/irregular-growth"}.get(g, str(g)))
        t.append({"1side": "one-sided", "skew": "skewed-two-sided", "2side": "two-sided"}.get(f.get("side"), "?"))
        sw = f.get("sweeps") or 0
        spr = f.get("sweeps_per_rec") or 0
        if sw < 20:
            t.append("rare-full-sweeps")
        elif spr >= 0.3:
            t.append("full-sweep-per-new-cell")
        else:
            t.append("partial-sweeps")
        if (f.get("reversal_rate") or 0) > 0.3:
            t.append("zigzag-head(rev>0.3/step)")
        t.append(f.get("sub", "?"))
        dyn = f["dynf"]["dyn"]
        if dyn == "collatz-like":
            t.append("collatz-like(%s)" % (f["dynf"].get("transfer") or {}).get("ratio_exp"))
        elif dyn != "untraced":
            t.append(dyn)
        mg = f["dynf"].get("macro_growth")
        if mg and mg > 1.2:
            t.append("exponential-macro-growth(x%.2f)" % mg)
        if (f.get("pow2_frac") or 0) >= 0.5:
            t.append("power-of-two-exponents(nested-binary/fractal?)")
        if (f.get("n_nested_groups") or 0) >= 3:
            t.append("nested-repetition")
        if g in ("LOG", "LOGB") or dyn == "multiplicative":
            t.append("counter-like")
        return t
    out = {}
    for m, f in feats.items():
        out[m] = {
            "tags": tags_of(f),
            "id": f["id"],
            "cluster": cid[f["ckey"]],
            "cluster_key": f["ckey"],
            "cryptid_flag": f.get("cryptid_flag"),
            "features": {
                "steps": f["steps"],
                "growth": f.get("gbin"),
                "alpha": f.get("alpha"),
                "alpha_left": f.get("alpha_left"),
                "alpha_right": f.get("alpha_right"),
                "log_slope_cells_per_doubling": f.get("log_slope"),
                "dw_per_doubling_last": f.get("dw_per_doubling"),
                "width": f.get("final_width"),
                "left_ext": f.get("left_ext"),
                "right_ext": f.get("right_ext"),
                "side": f.get("side"),
                "side_pattern": f.get("side_pattern"),
                "density": f.get("density"),
                "reversal_rate": f.get("reversal_rate"),
                "sweeps": f.get("sweeps"),
                "sweep_exp": f.get("sweep_exp"),
                "rec_time_exp_beta": f.get("rec_beta"),
                "side_runs_tail": f.get("side_runs_tail"),
                "struct": f.get("struct"),
                "sub": f.get("sub"),
                "literal_frac": f.get("literal_frac"),
                "block_coverage": f.get("block_coverage"),
                "dominant_blocks": f.get("blocks"),
                "big_exponents": f.get("big_exps"),
                "n_exp_classes": f.get("n_exp_classes"),
                "final_nruns": f.get("final_nruns"),
                "runs_exp": f.get("runs_exp"),
                "unused_transitions": f.get("unused_transitions"),
                "snapshots": f.get("snapshots"),
                "dynamics": f.get("dynf"),
                "pow2_frac": f.get("pow2_frac"),
                "n_nested_groups": f.get("n_nested_groups"),
            },
        }
    json.dump({"meta": {"steps": 1 << logmax, "simulator": "tools_s1/sim.c", "analysis": "tools_s1/analyze.py + tools_s1/report.py",
                        "n_machines": len(out), "n_clusters": len(order),
                        "behavioural_duplicate_groups": dup_groups},
               "clusters": {cid[k]: {"key": k, "size": cnt[k], "flag": cluster_flags.get(k)} for k in order},
               "machines": out},
              open(adir + "/clusters.json", "w"), indent=1)

    hyp = {}
    try:
        hyp = json.load(open(adir + "/cluster_hypotheses.json"))
    except FileNotFoundError:
        pass
    L = []
    L.append("# BB(6) holdout triage clusters (s1-triage)\n")
    L.append("Generated by `tools_s1/report.py` from a direct simulation of every machine in `holdout.txt` for "
             "2^%d = %d steps (`tools_s1/sim.c`). **Heuristic triage, not proofs.** Growth exponent alpha is the "
             "slope of log(width) vs log(t) over the second half of the power-of-two checkpoints. Tape snapshots use greedy "
             "macro-compression (blocks up to 12 symbols, `(blk)^n`); `recL`/`recR` = the tape at the first new left/right "
             "record after the last checkpoints, `head` = head offset from the left end of the visited region.\n" % (logmax, 1 << logmax))
    L.append("Cluster key = `growth | side | structure`; `side`: 1side = >97% of the extension on one side, skew = >85%, "
             "2side otherwise. Structure is from the final tape: `regular-exponents` = all big exponents nearly equal (bouncer-like), "
             "`one-big-block` = a single block with exponent >= 16, `few-counters` = 2-4 distinct big exponents, `many-irregular-exponents` = >4 unrelated exponents (unary lists / multi-counters), "
             "`irregular` = >25% of the tape not covered by repeated blocks (binary-counter-like or chaotic).\n")
    L.append("| cluster | size | key | hypothesis (short) |\n|---|---|---|---|")
    for k in order:
        h = hyp.get(k, {}).get("short", "")
        L.append("| %s | %d | `%s` | %s |" % (cid[k], cnt[k], k, h))
    L.append("")
    crypt = [(m, f) for m, f in feats.items() if f.get("cryptid_flag")]
    if crypt:
        L.append("## Cryptid flags\n")
        for m, f in sorted(crypt, key=lambda x: idx.get(x[0], 0)):
            L.append("- `%s` (id %s, %s): %s" % (m, f["id"], cid[f["ckey"]], f["cryptid_flag"]))
        L.append("")
    if dup_groups:
        L.append("## Behavioural duplicate groups\n")
        L.append("Machines with identical width trajectory and identical final tape statistics (likely the same "
                 "behaviour on the reachable part of the table; one proof may cover the group):\n")
        for g in dup_groups:
            L.append("- " + ", ".join("`%s` (%s)" % (m, feats[m]["id"]) for m in g))
        L.append("")
    for k in order:
        members = [(m, f) for m, f in feats.items() if f["ckey"] == k]
        members.sort(key=lambda x: idx.get(x[0], 0))
        g, side, sub, dyn = k.split("|")
        al = [f["alpha"] for m, f in members if f.get("alpha") is not None]
        dens = [f["density"] for m, f in members if f.get("density") is not None]
        sweeps = collections.Counter(f.get("side_pattern") for m, f in members)
        L.append("## %s — `%s` (%d machines)\n" % (cid[k], k, len(members)))
        txt = GROWTH_TXT.get(g, g)
        auto = ("Growth: %s; median alpha %.2f (range %.2f–%.2f). Median tape density (fraction of 1s) %.2f. "
                "Record pattern: %s." % (txt, sorted(al)[len(al) // 2] if al else float("nan"), min(al) if al else float("nan"),
                                         max(al) if al else float("nan"), sorted(dens)[len(dens) // 2] if dens else float("nan"),
                                         ", ".join("%s ×%d" % kv for kv in sweeps.most_common())))
        hk = hyp.get(k) or hyp.get("|".join(k.split("|")[:3])) or {}
        h = hk.get("long")
        dyns = collections.Counter(f["dynf"]["dyn"] for m, f in members)
        rat = collections.Counter((f["dynf"].get("transfer") or {}).get("ratio_exp") for m, f in members if f["dynf"]["dyn"] in ("collatz-like", "multiplicative", "conservative"))
        mg = sorted(f["dynf"]["macro_growth"] for m, f in members if f["dynf"].get("macro_growth"))
        dtxt = "Dynamics labels: %s." % ", ".join("%s ×%d" % kv for kv in dyns.most_common())
        if rat:
            dtxt += " Transfer ratios (exponent units): %s." % ", ".join("%s ×%d" % kv for kv in rat.most_common(6))
        if mg:
            dtxt += " Median growth of the largest exponent between macro configurations: %.3f." % mg[len(mg) // 2]
        cl = cluster_flags.get(k)
        L.append(auto + " " + dtxt + (" " + DYN_TXT.get(dyn, "") if DYN_TXT.get(dyn) else "") + (" **Hypothesis:** " + h if h else "") + (" **%s**" % cl if cl else ""))
        L.append("")
        ex = members[:3] if not hyp.get(k, {}).get("examples") else [x for x in members if x[0] in hyp[k]["examples"]][:3] or members[:3]
        for m, f in ex:
            L.append("- `%s` (id %s; alpha %s; width %s; %s)" % (m, f["id"], f.get("alpha"), f.get("final_width"), f.get("side_pattern")))
            for d, t in (f.get("snapshots") or [])[-2:]:
                L.append("    - %s: `%s`" % (d, t[:400]))
        L.append("")
        L.append("<details><summary>all members</summary>\n")
        L.append(", ".join("`%s`" % f["id"] for m, f in members))
        L.append("\n</details>\n")
    open(adir + "/clusters.md", "w").write("\n".join(L))
    print("clusters:", len(order))
    for k in order:
        print(cid[k], cnt[k], k)

if __name__ == "__main__":
    main()
