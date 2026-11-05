#!/usr/bin/env python3
"""s1-triage: label-consistency check using same-table groups.

Members of a same-table group (analysis/same_table_groups.json) run the identical transition table and
differ only in the start state. For every member the cumulative per-transition use counts from the 2^36
macro run (analysis/transition_stats.jsonl, snapshots at ~2^30, 2^32, 2^34, 2^36) are mapped into the
reference table's state labels, and the use fractions in the LATE WINDOW (between the last two snapshots,
~2^34..2^36) are compared. Two members whose late-window use fractions agree to L1 distance < 0.01 are
"dynamically matched": their late regimes use the same transitions in the same proportions. (A cheap
fingerprint, not a proof of the same behaviour.) If matched members carry different behaviour families,
at least one family label is probably wrong, which gives an empirical estimate of label noise.

Output (JSON): per group, members (id, family, cluster, dyn label, transfer ratio, width at 2^36), the
pairwise late-window L1 distances, and summary counts. Usage:
  python3 sibling_consistency.py analysis > analysis/sibling_consistency.json
"""
import json, sys, os, itertools, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from same_table import mapping_to  # noqa: E402

MATCH = 0.01
CONFIDENT = ("collatz-like", "multiplicative", "divisive", "conservative", "additive")

def late_fracs(use, perm):
    """Late-window (last two snapshots) use fractions mapped into reference state labels."""
    u = json.loads(use) if isinstance(use, str) else use
    if not u or len(u) < 2:
        return None
    win = [b - a for a, b in zip(u[-2], u[-1])]
    s = sum(win) or 1
    fr = [0.0] * 12
    for s0 in range(6):
        for r in range(2):
            fr[perm[s0] * 2 + r] = win[s0 * 2 + r] / s
    return fr

def compute(groups, info):
    """groups: same_table_groups.json 'groups'; info: id -> {use, family, cluster, dyn, ratio}.
    Returns (per-group list, summary dict)."""
    out = []
    tot = collections.Counter()
    conf = collections.Counter()
    contra = []
    for gi, G in enumerate(groups):
        ref = G["reference_table"]
        mem = []
        for m in G["members"]:
            i = m["id"]
            if i not in info:
                continue
            mirror, perm = mapping_to(m["machine"], ref)
            fr = late_fracs(info[i].get("use"), perm)
            if fr is None:
                continue
            x = info[i]
            mem.append({"id": i, "family": x["family"], "cluster": x["cluster"], "dyn": x["dyn"], "ratio": x["ratio"],
                        "start_state_in_reference": m["start_state_in_reference"], "late_use_frac_ref": [round(v, 4) for v in fr]})
        pairs = []
        for a, b in itertools.combinations(range(len(mem)), 2):
            A, B = mem[a], mem[b]
            d = sum(abs(x - y) for x, y in zip(A["late_use_frac_ref"], B["late_use_frac_ref"]))
            matched = d < MATCH
            same_fam = A["family"][:2] == B["family"][:2]
            same_dyn = A["dyn"] == B["dyn"]
            tot[(matched, same_fam)] += 1
            tot[("dyn", matched, same_dyn)] += 1
            if matched and not same_fam:
                conf[tuple(sorted((A["family"][:2], B["family"][:2])))] += 1
            if matched and A["dyn"] in CONFIDENT and B["dyn"] in CONFIDENT and (A["dyn"], A["ratio"]) != (B["dyn"], B["ratio"]):
                contra.append({"group": "T%03d" % (gi + 1), "a": A["id"], "b": B["id"], "a_label": "%s %s %s" % (A["family"][:2], A["dyn"], A["ratio"]),
                               "b_label": "%s %s %s" % (B["family"][:2], B["dyn"], B["ratio"])})
            pairs.append({"a": A["id"], "b": B["id"], "late_l1": round(d, 4), "matched": matched, "same_family": same_fam, "same_dyn": same_dyn})
        out.append({"group": "T%03d" % (gi + 1), "reference_table": ref, "members": mem, "pairs": pairs})
    summary = {
        "match_threshold_l1": MATCH,
        "pairs_total": sum(v for k, v in tot.items() if k[0] in (True, False)),
        "matched_pairs": tot[(True, True)] + tot[(True, False)],
        "matched_same_family": tot[(True, True)], "matched_diff_family": tot[(True, False)],
        "unmatched_same_family": tot[(False, True)], "unmatched_diff_family": tot[(False, False)],
        "matched_same_dyn": tot[("dyn", True, True)], "matched_diff_dyn": tot[("dyn", True, False)],
        "matched_family_confusions": {"%s/%s" % k: v for k, v in conf.most_common()},
        "matched_confident_contradictions": contra,
    }
    return out, summary

def main():
    adir = sys.argv[1]
    cl = json.load(open(os.path.join(adir, "clusters.json")))["machines"]
    info = {}
    for v in cl.values():
        dy = v["features"].get("dynamics") or {}
        info[v["id"]] = {"family": v["family"], "cluster": v["cluster"], "dyn": dy.get("dyn"), "ratio": (dy.get("transfer") or {}).get("ratio_exp")}
    for line in open(os.path.join(adir, "transition_stats.jsonl")):
        d = json.loads(line)
        if d["id"] in info:
            info[d["id"]]["use"] = d["use"]
    groups = json.load(open(os.path.join(adir, "same_table_groups.json")))["groups"]
    out, summary = compute(groups, info)
    json.dump({"rule": RULE, "summary": summary, "groups": out}, sys.stdout, indent=1)

RULE = " ".join(__doc__.split("\n\n")[1].split())

if __name__ == "__main__":
    main()
