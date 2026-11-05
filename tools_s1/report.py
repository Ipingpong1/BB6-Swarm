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
    "SUBLOG": "tape width grows slower than a clean power law and not cleanly logarithmic (irregular / very slow)",
    "BOUNDED?": "no tape growth over the last checkpoints",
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

def main():
    feats = json.load(open(sys.argv[1]))
    adir = sys.argv[2]
    hold = [l.split() for l in open(sys.argv[3]) if l.strip()]
    logmax = int(sys.argv[4])
    idx = {m: i for i, (_, m) in enumerate(hold)}
    for m, f in feats.items():
        f["sub"] = subkind(f)
        side = f.get("side", "?")
        g = f.get("gbin", "?")
        f["ckey"] = "%s|%s|%s" % (g, side, f["sub"])
    # merge small clusters: key -> gbin|side|misc -> gbin|misc
    cnt = collections.Counter(f["ckey"] for f in feats.values())
    for f in feats.values():
        if cnt[f["ckey"]] < 4:
            f["ckey"] = "%s|%s|misc" % (f["gbin"], f["side"])
    cnt = collections.Counter(f["ckey"] for f in feats.values())
    for f in feats.values():
        if cnt[f["ckey"]] < 4:
            f["ckey"] = "%s|*|misc" % f["gbin"]
    cnt = collections.Counter(f["ckey"] for f in feats.values())
    order = sorted(cnt, key=lambda k: (-cnt[k], k))
    cid = {k: "C%02d" % (i + 1) for i, k in enumerate(order)}

    # behavioural duplicates: identical width trajectory + identical final tape
    sig = collections.defaultdict(list)
    for m, f in feats.items():
        s = (tuple(f.get("dw_per_doubling", [])), f.get("final_width"), f.get("final_hash"), f.get("left_ext"), f.get("right_ext"))
        sig[s].append(m)
    dup_groups = [sorted(v, key=lambda m: idx.get(m, 0)) for v in sig.values() if len(v) > 1]

    out = {}
    for m, f in feats.items():
        out[m] = {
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
            },
        }
    json.dump({"meta": {"steps": 1 << logmax, "simulator": "tools_s1/sim.c", "analysis": "tools_s1/analyze.py + tools_s1/report.py",
                        "n_machines": len(out), "n_clusters": len(order),
                        "behavioural_duplicate_groups": dup_groups},
               "clusters": {cid[k]: {"key": k, "size": cnt[k]} for k in order},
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
        g, side, sub = k.split("|")
        al = [f["alpha"] for m, f in members if f.get("alpha") is not None]
        dens = [f["density"] for m, f in members if f.get("density") is not None]
        sweeps = collections.Counter(f.get("side_pattern") for m, f in members)
        L.append("## %s — `%s` (%d machines)\n" % (cid[k], k, len(members)))
        txt = GROWTH_TXT.get(g, g)
        auto = ("Growth: %s; median alpha %.2f (range %.2f–%.2f). Median tape density (fraction of 1s) %.2f. "
                "Record pattern: %s." % (txt, sorted(al)[len(al) // 2] if al else float("nan"), min(al) if al else float("nan"),
                                         max(al) if al else float("nan"), sorted(dens)[len(dens) // 2] if dens else float("nan"),
                                         ", ".join("%s ×%d" % kv for kv in sweeps.most_common())))
        h = hyp.get(k, {}).get("long")
        L.append(auto + (" **Hypothesis:** " + h if h else ""))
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
