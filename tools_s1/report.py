#!/usr/bin/env python3
"""s1-triage: cluster machines from features_raw.json and write analysis/clusters.json + analysis/clusters.md.
Usage: python3 report.py <features_raw.json> <analysis_dir> <holdout.txt> <max_log2_steps>
Heuristic triage only. Cluster hypotheses are informal guesses, not claims.
"""
import itertools, json, sys, collections, math
from fractions import Fraction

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
    "divisive": "Sweep-level dynamics: transfer rule with ratio 1/q (q units of one block are consumed per unit produced): repeated halving/division, typical of unary->binary style counters; needs a residue split but no multiplication by a non-integer.",
    "irregular-dyn": "Sweep-level dynamics: no dominant repeated rule between sweep-end configurations (counter-like or chaotic at the sweep level).",
    "weak-transfer": "Sweep-level dynamics: a transfer rule exists but explains <10% of sweep-end events (mixed behaviour).",
    "untraced": "",
    "*": "Mixed sweep-level dynamics (cluster merged across dynamics labels).",
    "c-": "Coarse sweep rule (blocks identified up to rotation, glue folded into segments; noisier than the exact-shape rule): ",
}

FAMILY_TXT = {
    "F1-cryptid-like": ("Cryptid-like / Collatz-like", "Known Cryptids plus machines whose sweep-level transfer rule has a non-integer ratio p/q with p >= 2 (Antihydra: 3/2). Each macro step needs a case split modulo q, and the fate of the machine depends on the long-run statistics of residues -- the hallmark of Collatz-like Cryptids. **Low priority for proof attempts** unless a specific machine's fitted macro map shows a deterministic structure (e.g. a side counter that is never decremented)."),
    "F2-exponential-counter": ("Exponential (multiplicative) counters", "A dominant transfer rule with integer ratio k>=2 (or 1/q, 'divisive'), or a 1:1 sweep rule whose macro configurations grow by an integer factor >= 2: a block is consumed to produce k times as many units of another (e.g. 28830 `1^2 (01)^n 1^m`, delta (+2,-1)). Counter values grow geometrically between macro steps. These are the classic shape of machines that are provable with an accelerated rule system plus an inductive invariant (sligocki-style rule validation), provided the boundary cases (when the consumed block runs out) are finite in number. **Good proof targets.**"),
    "F3-log-counter": ("Log-growth counters", "Width only ~100-600 after 2^31 steps, growing by a roughly constant number of cells per doubling of time (`LOG`) or with occasional bursts (`LOGB`). Exponential time per new cell: binary(-like) counters whose digits are irregular short words. Candidates for counter-specialised deciders (FAR/CPS with larger windows, carry-rule induction); the bursty ones may hide more complex (possibly Cryptid-like) carry behaviour."),
    "F4-drifting-engine": ("Drifting engines", "Near-linear or super-sqrt growth (alpha 0.6-1.0): a short complex 'engine' at the moving end leaves a long simple trail (often `1^n`). The engine's internal counter grows slowly, so the drift speed decreases slowly. Candidates for translated-cycler / shift-overflow-counter style arguments with acceleration."),
    "F5-cubic-multicounter": ("Cubic-time multi-counters", "Width ~ t^(1/3): every new cell costs ~w^2 steps, i.e. counters are moved cell-by-cell with a full sweep per unit. Tapes are 2-6 long unary blocks. Hypothesis: nested-loop counter machines; dynamics label inside each cluster tells whether the transfers are conservative, multiplicative or Collatz-like."),
    "F6-bouncer-like": ("Bouncer-like", "Additive sweep dynamics (exponents grow by constants per sweep, nothing shrinks), equal big exponents, or 1:1 conservative transfers. These look like bouncers/shifters whose period or number of segments exceeds what standard bouncer deciders try. **Good targets for bouncer deciders with longer macro blocks / multi-segment support.**"),
    "F7-list-of-counters": ("Lists of counters (sqrt growth)", "One sweep per new cell (t ~ w^2) and the tape is a growing list of blocks with unrelated exponents, with no single dominant sweep rule (the shape keeps changing as blocks are added). Hypothesis: queue/tag-system-like or multi-digit mixed-radix counters. The largest and least understood family; worth deeper per-machine rule induction."),
    "F8-irregular-sweeper": ("Irregular sweepers", "Sqrt growth but the interior is not well described by repeated blocks (irregular words, small unary numbers, nested motifs). Hypothesis: substitution/fractal-like or small-counter lists."),
}

def family_of(f):
    dyn = f["dynf"]["dyn"]
    g = f.get("gbin")
    ph = f.get("phase") or {}
    if (f.get("cryptid_flag") or "").startswith("KNOWN") or dyn == "collatz-like" or f["dynf"].get("macro_collatz") \
            or (ph.get("phase_class") == "phase-collatz" and (dyn in ("multiplicative", "divisive") or (ph.get("main_key") or {}).get("type") == "exact")):
        return "F1-cryptid-like"
    mg = f["dynf"].get("macro_growth") or 0
    if dyn in ("multiplicative", "divisive") or (dyn in ("conservative", "additive") and mg >= 1.9 and abs(mg - round(mg)) <= 0.1):
        return "F2-exponential-counter"
    if g in ("LOG", "LOGB", "SUBLOG", "SLOWPOW"):
        return "F3-log-counter"
    if g in ("LIN", "P0.7"):
        return "F4-drifting-engine"
    if g == "CBRT":
        return "F5-cubic-multicounter"
    if dyn in ("additive", "conservative") or f.get("sub") == "regular-exponents":
        return "F6-bouncer-like"
    if f.get("sub") in ("many-irregular-exponents", "few-counters"):
        return "F7-list-of-counters"
    # a genuine unary list (1^a 0 1^b 0 ...) is a list of counters whatever its literal fraction; before 12:50 these
    # fell to F8 when literal_frac > 0.25, which split same-table siblings (T002: literal_frac 0.205..0.373)
    if (f.get("unary_list") or {}).get("genuine"):
        return "F7-list-of-counters"
    return "F8-irregular-sweeper"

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
    small = False
    tr = r.get("transfer") or {}
    try:
        fr = Fraction(tr.get("ratio_exp", "0"))
        small = fr.denominator <= 6 and fr.numerator <= 16
    except Exception:
        pass
    if "non-integer" in lab and "weak" not in lab and small and fr.numerator == 1:
        dyn = "divisive"
    elif "non-integer" in lab and "weak" not in lab and small:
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
    out["dyn_source"] = "fine"
    if dyn in ("irregular-dyn", "weak-transfer"):
        ct = r.get("coarse_transfer")
        ca = r.get("coarse_additive")
        cdyn = None
        if ct and ct.get("frac", 0) >= 0.25:
            fr2 = Fraction(ct["ratio_exp"])
            out["coarse_transfer"] = ct
            if fr2 == 1:
                cdyn = "c-conservative"
            elif fr2.denominator == 1:
                cdyn = "c-x%d" % fr2.numerator
            elif fr2.numerator == 1 and fr2.denominator <= 6:
                cdyn = "c-divisive"
            elif fr2.denominator <= 6 and fr2.numerator <= 16:
                cdyn = "c-%s?" % ct["ratio_exp"]
        elif ca and ca.get("frac", 0) >= 0.5:
            cdyn = "c-additive"
            out["coarse_additive"] = ca
        wr = r.get("windowed_ratio")
        if wr and wr.get("stable"):
            fa = Fraction(wr["approx"])
            out["windowed_ratio"] = wr
            if fa == 1:
                cdyn = "w-1:1"
            elif fa.denominator == 1:
                cdyn = "w-x%d" % fa.numerator
            elif fa.numerator == 1:
                cdyn = "w-div%d" % fa.denominator
            else:
                cdyn = "w-%s~" % wr["approx"]
        out["coarse_dyn"] = cdyn
    out["dyn"] = dyn
    mc = r.get("macro_configs") or []
    if len(mc) >= 3:
        drifts = []
        n0 = len(mc[0][1])
        per = [[] for _ in range(n0)]
        for (t0, a), (t1, b) in zip(mc, mc[1:]):
            if len(a) == len(b) == n0 and a:
                for i in range(n0):
                    if a[i] >= 8:
                        per[i].append(b[i] / a[i])
                drifts.append([y - x for x, y in zip(a, b)])
        meds = [sorted(p_)[len(p_) // 2] for p_ in per if len(p_) >= 2]
        if meds:
            out["macro_growth"] = round(max(meds), 4)   # fastest-growing coordinate
        out["macro_configs_tail"] = mc[-5:]
        if drifts:
            out["macro_drift_mean"] = [round(sum(d[k] for d in drifts) / len(drifts), 2) for k in range(n0)]
    out["run_lengths"] = r.get("run_lengths")
    return out

def write_dynamics_md(adir, feats, cid, idx):
    rows = [(m, f) for m, f in feats.items() if f["dynf"]["dyn"] in ("collatz-like", "multiplicative", "divisive", "conservative")]
    if not rows:
        return
    L = ["# Sweep-level dynamics of transfer-rule machines (s1-triage)\n",
         "Machines whose sweep-end configurations follow a dominant *transfer rule* (one block shrinks while another grows), "
         "from `tools_s1/trace.c` + `tools_s1/trace_analyze.py`; macro-step maps from `tools_s1/macro_fit.py` "
         "(x_i = exponents of the abstracted shape, macro configuration = start of each maximal run of the transfer rule; "
         "`[k/n]` = the fitted formula is exact on k of n observed macro steps). **Heuristic, empirically fitted, not proofs.**\n",
         "Reading guide: non-integer ratio p/q => macro step needs a case split mod q => Collatz-like. "
         "A side counter that strictly decreases every macro step => the machine's fate is decided when it runs out ('probviously halting' Cryptids look like this). "
         "A side counter doing a +/- random walk => Antihydra-like. Exact maps with non-decreasing side counters => candidates for an accelerated inductive non-halting proof.\n"]
    for dyn in ("collatz-like", "multiplicative", "divisive", "conservative"):
        sel = sorted([x for x in rows if x[1]["dynf"]["dyn"] == dyn], key=lambda x: idx.get(x[0], 0))
        L.append("## %s (%d machines)\n" % (dyn, len(sel)))
        for m, f in sel:
            d = f["dynf"]
            tr = d.get("transfer") or {}
            L.append("- `%s` (id %s, %s) ratio **%s**%s, delta %s on blocks of length %s; %s" % (
                m, f["id"], cid[f["ckey"]], tr.get("ratio_exp"), " (coarse shape match)" if d.get("dyn_source") == "coarse" else "", tr.get("delta"), tr.get("block_lens"),
                (f.get("cryptid_flag") or "")[:90]))
            td = (d.get("top_deltas") or [{}])[0]
            if td:
                L.append("    - shape `%s` (side %s, state %s)" % (td.get("shape", "")[:160], td.get("side"), td.get("state")))
            mf = d.get("macro_fit")
            if mf:
                L.append("    - macro map (q=%s, exact %.0f%% over %s macro steps, growth x%s): %s" % (
                    mf.get("q"), 100 * (mf.get("exact_frac") or 0), mf.get("n_macro"), mf.get("growth_median"),
                    "; ".join(mf.get("dominant_rule") or [])))
                if mf.get("other_rules"):
                    L.append("    - side counters: %s" % "; ".join((mf.get("other_rules") or [])[:6]))
                if d.get("macro_verdict"):
                    L.append("    - reading: %s" % "; ".join(d["macro_verdict"]))
        L.append("")
    open(adir + "/dynamics.md", "w").write("\n".join(L))

def sibling_groups(machines):
    """Connected components of the graph 'canonical transition tables differ in <= 2 of 12 entries'."""
    sys.path.insert(0, __file__.rsplit("/", 1)[0])
    from analyze import canon
    T = {}
    for m in machines:
        c = canon(m).split("_")
        T[m] = [g[k:k + 3] for g in c for k in (0, 3)]
    ms = list(machines)
    par = {m: m for m in ms}
    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    edges = []
    for a in range(len(ms)):
        ta = T[ms[a]]
        for b in range(a + 1, len(ms)):
            d = sum(1 for x, y in zip(ta, T[ms[b]]) if x != y)
            if d <= 2:
                edges.append((ms[a], ms[b], d))
                par[find(ms[a])] = find(ms[b])
    comp = collections.defaultdict(list)
    for m in ms:
        comp[find(m)].append(m)
    groups = sorted([g for g in comp.values() if len(g) > 1], key=lambda g: (-len(g), min(g)))
    return groups, edges

def main():
    feats = json.load(open(sys.argv[1]))
    adir = sys.argv[2]
    trace = {}
    anchor = {}
    if len(sys.argv) > 5:
        for fn in sys.argv[5:]:
            for line in open(fn):
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if "anchor" in fn.rsplit("/", 1)[-1]:
                    anchor[r["machine"]] = (dyn_features(r), r.get("anchor"))
                else:
                    trace[r["machine"]] = dyn_features(r)
    for m, (af, an) in anchor.items():
        base = trace.get(m)
        if base is None:
            continue
        if base["dyn"] in ("irregular-dyn", "weak-transfer") and af["dyn"] not in ("irregular-dyn", "weak-transfer", "untraced") \
                and af.get("dyn_source") == "fine":
            af = dict(af)
            af["dyn_source"] = "anchor(transition %s)" % ("ABCDEF"[an // 2] + str(an % 2) if isinstance(an, int) and an >= 0 else an)
            af["sweep_level"] = {"dyn": base["dyn"], "trace_label": base.get("trace_label")}
            trace[m] = af
        elif base["dyn"] in ("irregular-dyn", "weak-transfer") and not base.get("coarse_dyn") \
                and (af.get("coarse_dyn") or "").startswith("w-"):
            base = dict(base)
            base["coarse_dyn"] = af["coarse_dyn"]
            base["windowed_ratio"] = af.get("windowed_ratio")
            base["coarse_source"] = "anchor(transition %s)" % ("ABCDEF"[an // 2] + str(an % 2) if isinstance(an, int) and an >= 0 else an)
            trace[m] = base
    for m, f in feats.items():
        f["dynf"] = trace.get(m, {"dyn": "untraced"})
    # optional macro-step fits (tools_s1/macro_fit.py output)
    fits = {}
    try:
        for line in open(adir + "/macro_fits.jsonl"):
            r = json.loads(line)
            fits[r["machine"]] = r
    except FileNotFoundError:
        pass
    try:
        lr = json.load(open(adir + "/long_runs.json"))
    except FileNotFoundError:
        lr = {}
    for m, f in feats.items():
        if m in lr:
            f["long_run"] = lr[m]
    for fn, key in (("/transition_stats.jsonl", "late_stats"), ("/snapshots.jsonl", "long_snapshots"), ("/phase_level.jsonl", "phase"),
                    ("/rare_contexts_2e36.jsonl", "rare_ctx"), ("/phase_macro.jsonl", "phase_macro"), ("/stage_scan.jsonl", "stage_scan")):
        try:
            for line in open(adir + fn):
                r = json.loads(line)
                if r["machine"] in feats:
                    feats[r["machine"]][key] = r
        except FileNotFoundError:
            pass
    try:
        stg = json.load(open(adir + "/same_table_groups.json"))
    except FileNotFoundError:
        stg = {"groups": []}
    byid = {f["id"]: m for m, f in feats.items()}
    for gi, g in enumerate(stg["groups"]):
        for r in g["members"]:
            if r["id"] in byid:
                feats[byid[r["id"]]]["same_table"] = {"group": "T%03d" % (gi + 1), "start_state_in_reference": r["start_state_in_reference"],
                                                      "reference_table": g["reference_table"], "others": [x["id"] for x in g["members"] if x["id"] != r["id"]]}
    nh = {}
    try:
        for line in open(adir + "/near_halt.jsonl"):
            r = json.loads(line)
            nh[r["machine"]] = r
    except FileNotFoundError:
        pass
    for m, f in feats.items():
        if m in nh:
            r = nh[m]
            f["near_halt"] = {"visits_to_halting_state": r["n_visits"], "within_steps": r["sim_steps"],
                              "silent_since": (r["last_times"] or [0])[-1],
                              "first_visit_times": r["first_times"], "last_visit_times": r["last_times"],
                              "distinct_local_contexts": r["n_contexts"], "top_contexts": r["top_contexts"][:3]}
    try:
        rob = json.load(open(adir + "/collatz_robustness.json"))
    except FileNotFoundError:
        rob = {}
    for m, f in feats.items():
        if m in rob:
            f["dynf"]["robust_late_start"] = rob[m]["stable"]
            f["dynf"]["ratio_late_start"] = rob[m]["ratio_start_2^26"]
    for m, f in feats.items():
        r = fits.get(m)
        if not r or "q" not in r:
            continue
        f["dynf"]["macro_fit"] = {k: r.get(k) for k in ("q", "exact_frac", "dominant", "dominant_rule", "other_rules", "drift", "growth_median", "n_macro")}
        dr = r.get("drift") or {}
        verdict = []
        if any(v["max"] < 0 for v in dr.values()):
            verdict.append("side-counter strictly decreasing every macro step (probviously halting? / boundary behaviour decides)")
        if any(v["min"] < 0 < v["max"] for v in dr.values()):
            verdict.append("side-counter random walk (Antihydra-like)")
        if dr and all(v["min"] >= 0 for v in dr.values()) and r.get("exact_frac", 0) >= 0.99:
            verdict.append("exact macro map with non-decreasing side counters (candidate for an accelerated inductive proof)")
        if (r.get("growth_median") or 0) > 1.2:
            verdict.append("dominant counter grows x%.3f per macro step" % r["growth_median"])
        g = r.get("growth_median")
        if g and (r.get("n_macro") or 0) >= 8 and (r.get("exact_frac") or 0) >= 0.5:
            ap = Fraction(g).limit_denominator(4)
            if ap.denominator > 1 and abs(g - float(ap)) <= 0.02 * g:
                f["dynf"]["macro_collatz"] = str(ap)
                verdict.append("macro-level growth ≈ %s per macro step (non-integer) => Collatz-like at the macro level" % ap)
        # resemblance to known Cryptid mechanisms (side-counter behaviour across macro steps)
        res_kind = None
        for v in dr.values():
            if v["max"] < 0:
                res_kind = "probviously-halting-like (side counter strictly decreasing; cf. 24009)"
                break
            if v["min"] < 0 < v["max"]:
                fp, mp, mn = v.get("frac_pos", 0), v.get("median_pos", 0), v.get("median_neg", 0)
                if fp < 0.25 and mn and mp > 10 * abs(mn):
                    res_kind = "countdown-with-refills (side counter counts down, rare large refills; cf. 166535, 155226)"
                else:
                    res_kind = "antihydra-like (side counter performs a small-step +/- walk; cf. 9785)"
        if res_kind:
            f["dynf"]["cryptid_resemblance"] = res_kind
        f["dynf"]["macro_verdict"] = verdict
    adir = sys.argv[2]
    hold = [l.split() for l in open(sys.argv[3]) if l.strip()]
    logmax = int(sys.argv[4])
    idx = {m: i for i, (_, m) in enumerate(hold)}
    for m, f in feats.items():
        f["sub"] = subkind(f)
        side = f.get("side", "?")
        g = f.get("gbin", "?")
        f["family"] = family_of(f)
        ph0 = f.pop("phase", None)
        f["family0"] = family_of(f)          # family without the phase-level check
        if ph0 is not None:
            f["phase"] = ph0
        sub = f["sub"]
        if f["family"] in ("F7-list-of-counters", "F8-irregular-sweeper") and f["dynf"].get("coarse_dyn"):
            sub = f["dynf"]["coarse_dyn"]
        if f["family"] == "F7-list-of-counters" and f["sub"] not in ("many-irregular-exponents", "few-counters") and not f["dynf"].get("coarse_dyn"):
            sub = "unary-list"
        ph = f.get("phase") or {}
        if f["family"] == "F2-exponential-counter" and ph.get("phase_class") in ("phase-irregular", "phase-clean"):
            sub = ph["phase_class"]
        if not f["family"].startswith(("F1", "F2")) and ph.get("phase_class") == "phase-collatz":
            sub = "phase-x%s" % ph.get("phase_ratio")      # Collatz-like stage growth but not moved to F1 (weak sweep rule / coarse key)
        if f["family"] == "F1-cryptid-like" and ph.get("phase_class") == "phase-collatz" and not (f.get("family0") or "").startswith("F1"):
            sub = "phase-x%s" % ph.get("phase_ratio")      # moved to F1 by the phase check (F1 originals keep their sub-cluster)
        if f["family"] == "F3-log-counter":
            bt = f.get("burst_time_ratio")
            if bt and 1.9 <= bt["median"] <= 2.05 and bt["max"] - bt["min"] <= 0.4:
                sub = "doubling-records"
            elif bt:
                sub = "irregular-record-timing"
        f["ckey"] = "%s|%s|%s|%s" % (f["family"], g, side, sub)
    for f in feats.values():
        f["ckey0"] = f["ckey"]             # key before merging small subgroups
    # merge small clusters: drop structure, then side, then growth
    for level in range(3):
        cnt = collections.Counter(f["ckey"] for f in feats.values())
        for f in feats.values():
            if cnt[f["ckey"]] < 4:
                parts = f["ckey"].split("|")
                parts[3 - level] = "*"
                f["ckey"] = "|".join(parts)
    cnt = collections.Counter(f["ckey"] for f in feats.values())
    fam_order = sorted(FAMILY_TXT)
    order = sorted(cnt, key=lambda k: (fam_order.index(k.split("|")[0]), -cnt[k], k))
    cid = {k: "C%02d" % (i + 1) for i, k in enumerate(order)}

    # ---- label reliability checks (do not change families; they only flag doubtful labels)
    # (a) multi-rule sweeps: >= 2 frequent sweep-level macro steps (count >= 30% of the most frequent one) with different
    #     exponent-unit transfer ratios -> the single dyn label describes only the most frequent step.
    for m, f in feats.items():
        td = f["dynf"].get("top_deltas") or []
        if not td:
            continue
        top = td[0]["count"]
        rs = []
        for t in td:
            if t["count"] < 0.3 * top:
                continue
            p_ = sum(x for x in t["delta"] if x > 0)
            n_ = -sum(x for x in t["delta"] if x < 0)
            rs.append(str(Fraction(p_, n_)) if n_ else ("inf" if p_ else "0"))
        # ratios within 5% of each other count as the same rule (an affine step x -> a x + b observed at different x,
        # e.g. 64/127 and 32/63 are both the halving rule)
        cls = []
        for r in rs:
            v = math.inf if r == "inf" else float(Fraction(r))
            if not any(v == w or (0 < v < math.inf and 0 < w < math.inf and abs(v - w) / max(v, w) <= 0.05) for w in cls):
                cls.append(v)
        if len(cls) > 1:
            f["multi_rule"] = rs
    # (b) same-table siblings with matching late-window transition use (see tools_s1/sibling_consistency.py)
    sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
    from sibling_consistency import compute as sib_compute
    sib_info = {f["id"]: {"use": f["late_stats"].get("use"), "family": f["family"], "cluster": cid[f["ckey"]], "dyn": f["dynf"]["dyn"],
                          "ratio": (f["dynf"].get("transfer") or {}).get("ratio_exp")} for f in feats.values() if f.get("late_stats")}
    sib_groups, sib_summary = sib_compute(stg["groups"], sib_info) if stg["groups"] else ([], {})
    for G in sib_groups:
        M = {x["id"]: x for x in G["members"]}
        for pr in G["pairs"]:
            if not pr["matched"]:
                continue
            for a, b in ((pr["a"], pr["b"]), (pr["b"], pr["a"])):
                feats[byid[a]].setdefault("matched_siblings", []).append(
                    {"id": b, "group": G["group"], "family": M[b]["family"], "dyn": M[b]["dyn"], "ratio": M[b]["ratio"], "late_l1": pr["late_l1"]})
    if sib_groups:
        json.dump({"rule": __import__("sibling_consistency").RULE, "summary": sib_summary, "groups": sib_groups},
                  open(adir + "/sibling_consistency.json", "w"), indent=1)

    # behavioural duplicates: identical width trajectory + identical final tape
    sig = collections.defaultdict(list)
    for m, f in feats.items():
        s = (tuple(f.get("dw_per_doubling", [])), f.get("final_width"), f.get("final_hash"), f.get("left_ext"), f.get("right_ext"))
        sig[s].append(m)
    dup_groups = [sorted(v, key=lambda m: idx.get(m, 0)) for v in sig.values() if len(v) > 1]

    cluster_flags = {}
    resem = collections.Counter(f["dynf"].get("cryptid_resemblance", "").split(" (")[0] for f in feats.values()
                                if f["family"] == "F1-cryptid-like" and f["dynf"].get("cryptid_resemblance"))
    for k in order:
        mem = [f for f in feats.values() if f["ckey"] == k]
        known = [f for f in mem if f.get("cryptid_flag", "") and f["cryptid_flag"].startswith("KNOWN")]
        coll = [f for f in mem if f["dynf"]["dyn"] == "collatz-like"]
        wcoll = [f for f in mem if (f["dynf"].get("coarse_dyn") or "").endswith("~")]
        pcoll = [f for f in mem if (f.get("phase") or {}).get("phase_class") == "phase-collatz" and f["family"].startswith("F1")]
        mcoll = [f for f in mem if f["dynf"].get("macro_collatz")]
        if known or len(coll) >= 0.5 * len(mem) or k.startswith("F1-"):
            rs = collections.Counter(f["dynf"].get("cryptid_resemblance", "").split(" (")[0] for f in mem if f["dynf"].get("cryptid_resemblance"))
            why = []
            if coll:
                why.append("%d Collatz-like at sweep level" % len(coll))
            if mcoll:
                why.append("%d at macro level" % len(mcoll))
            if pcoll:
                why.append("%d at phase level (stage totals x%s)" % (len(pcoll), "/".join(sorted({f["phase"]["phase_ratio"] for f in pcoll}))))
            cluster_flags[k] = "CRYPTID-LIKE cluster (%d members): %s%s%s." % (
                len(mem), "; ".join(why) or "F1 member(s)", (", contains known Cryptid(s) " + ", ".join(f["id"] for f in known)) if known else "",
                ("; resemblance by macro-step side counters: " + ", ".join("%s ×%d" % kv for kv in rs.most_common())) if rs else "")
        elif len(wcoll) >= 0.5 * len(mem):
            cluster_flags[k] = "POSSIBLY CRYPTID-LIKE cluster: %d/%d members have a stable non-integer windowed transfer ratio (approximate measurement)." % (len(wcoll), len(mem))
    for f in feats.values():
        if f["dynf"].get("macro_collatz") and not f.get("cryptid_flag") and f["dynf"]["dyn"] != "collatz-like":
            f["cryptid_flag"] = "COLLATZ-LIKE (macro level): sweep rule %s but macro configurations grow by ≈%s per step" % (
                (f["dynf"].get("transfer") or {}).get("ratio_exp"), f["dynf"]["macro_collatz"])
        ph = f.get("phase") or {}
        if ph.get("phase_class") == "phase-collatz" and not f.get("cryptid_flag"):
            tr = f["dynf"].get("transfer") or {}
            f["cryptid_flag"] = "COLLATZ-LIKE (phase level): %s stage totals grow by a constant ≈%s per stage (%s)" % (
                ("sweep ratio %s (cells %s) but" % (tr.get("ratio_exp"), tr.get("ratio_cells"))) if tr.get("ratio_exp") else "no single sweep transfer rule;",
                ph.get("phase_ratio"), ph.get("stage_label"))
        if f["dynf"]["dyn"] == "collatz-like" and not f.get("cryptid_flag"):
            tr = f["dynf"].get("transfer") or {}
            f["cryptid_flag"] = "COLLATZ-LIKE (behavioural%s): sweep transfer ratio %s, delta %s" % (
                ", UNSTABLE under later start" if f["dynf"].get("robust_late_start") is False else "", tr.get("ratio_exp"), tr.get("delta"))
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
        if f["dynf"].get("cryptid_resemblance"):
            t.append("resembles:" + f["dynf"]["cryptid_resemblance"].split(" (")[0])
        if f["dynf"].get("coarse_dyn"):
            t.append(("windowed-sweep-rule:" if f["dynf"]["coarse_dyn"].startswith("w-") else "coarse-sweep-rule:") + f["dynf"]["coarse_dyn"][2:])
        mg = f["dynf"].get("macro_growth")
        if mg and mg > 1.2:
            t.append("exponential-macro-growth(x%.2f)" % mg)
        if (f.get("pow2_frac") or 0) >= 0.5:
            t.append("power-of-two-exponents(nested-binary/fractal?)")
        if (f.get("n_nested_groups") or 0) >= 3:
            t.append("nested-repetition")
        lrf = f.get("long_run")
        if lrf and lrf.get("alpha_long") is not None and f.get("alpha") is not None and abs(lrf["alpha_long"] - f["alpha"]) > 0.1:
            t.append("growth-regime-change(alpha %.2f -> %.2f over 2^28..2^%d)" % (f["alpha"], lrf["alpha_long"], round(math.log2(lrf["steps"]))))
        if lrf and lrf.get("alpha_late") is not None and lrf["alpha_late"] < 0.05 and (lrf.get("width_cells") or 0) > 1000 and (f.get("alpha") or 0) > 0.3:
            t.append("width-stalled-late(no growth 2^%d..2^%d)" % (round(math.log2(lrf["points"][-2][0])), round(math.log2(lrf["points"][-1][0]))))
        ul = f.get("unary_list") or {}
        if ul.get("genuine"):
            t.append("unary-list(%d entries, median %d%s)" % (ul["n"], ul["median"],
                     (", all ≡%d mod %d" % (ul["residue"], ul["common_modulus"])) if ul.get("common_modulus", 0) > 1 else ""))
        nhf = f.get("near_halt")
        if nhf and nhf["visits_to_halting_state"] <= 50:
            t.append("rare-near-halt(%d visits, %d context%s)" % (nhf["visits_to_halting_state"], nhf["distinct_local_contexts"],
                                                                "" if nhf["distinct_local_contexts"] == 1 else "s"))
        rc = f.get("rare_ctx")
        if rc:
            t.append("halting-entry-contexts-to-2^%d(%d entries, %d context%s%s)" % (round(math.log2(rc["steps"])), rc["n_entries"], rc["n_contexts"], "" if rc["n_contexts"] == 1 else "s",
                     ", single within %d cells" % rc["single_radius"] if rc["n_contexts"] > 1 and "single_radius" in rc else ""))
        st = f.get("same_table")
        if st:
            t.append("same-table-as(%s; %s)" % (",".join(st["others"]), st["group"]))
        trc = f["dynf"].get("transfer") or {}
        if trc.get("ratio_cells") and "/" in str(trc["ratio_cells"]) and "/" not in str(trc.get("ratio_exp", "")):
            t.append("non-integer-cell-ratio(%s cells, x%s blocks)" % (trc["ratio_cells"], trc.get("ratio_exp")))
        ph = f.get("phase")
        if ph and ph.get("phase_class"):
            t.append("%s(%s%s)" % (ph["phase_class"], ph.get("stage_label"), ", " + ph["rule_label"] if ph.get("rule_label") not in (None, "no-simple-rule") else ""))
        ls = f.get("late_stats")
        if ls:
            lg = lambda x: round(math.log2(x))
            w0, w1 = lg(ls["snapshot_t"][0]), lg(ls["snapshot_t"][-1])
            for hv in ls["halting_visits"]:
                if hv["visits_in_window"] == 0:
                    t.append("halting-state-silent(%s not entered in 2^%d..2^%d; last entry at t=%d)" % (hv["state"], w0, w1, hv["last_visit"]))
                elif hv["visit_exponent"] is not None and hv["visit_exponent"] < 0.3:
                    t.append("halting-state-sparse(%s: %d entries in 2^%d..2^%d, exponent %.2f)" % (hv["state"], hv["visits_in_window"], w0, w1, hv["visit_exponent"]))
            if ls["late_unused"]:
                t.append("transient-transitions(%s unused in 2^%d..2^%d)" % (",".join(ls["late_unused"]), w0, w1))
            if ls["late_core_states"] < 6:
                t.append("late-core-%d-states" % ls["late_core_states"])
        if g in ("LOG", "LOGB") or dyn == "multiplicative":
            t.append("counter-like")
        if f.get("multi_rule"):
            t.append("multi-rule-sweeps(ratios %s)" % ",".join(f["multi_rule"]))
        sc = [x for x in f.get("matched_siblings", []) if x["family"][:2] != f["family"][:2]]
        if sc:
            t.append("family-differs-from-matched-sibling(%s)" % ",".join("%s:%s" % (x["id"], x["family"][:2]) for x in sc))
        return t
    def consensus_of(f):
        """Strict-majority family among the machine and its matched same-table siblings (None if no strict majority
        or no matched sibling). Offered as an alternative label; families are NOT changed by it."""
        ms = f.get("matched_siblings") or []
        if not ms:
            return None
        c = collections.Counter([f["family"]] + [x["family"] for x in ms])
        top, n = c.most_common(1)[0]
        return top if n * 2 > len(ms) + 1 else None
    sgroups, sedges = sibling_groups(list(feats))
    sib_of = {}
    for i, g in enumerate(sgroups):
        for m in g:
            sib_of[m] = "S%02d" % (i + 1)
    out = {}
    for m, f in feats.items():
        out[m] = {
            "sibling_group": sib_of.get(m),
            "tags": tags_of(f),
            "id": f["id"],
            "cluster": cid[f["ckey"]],
            "cluster_key": f["ckey"],
            "family": f["family"],
            "family_before_phase_check": f["family0"] if f.get("family0") != f["family"] else None,
            "same_table_group": f.get("same_table"),
            "cryptid_flag": f.get("cryptid_flag"),
            "label_checks": ({"multi_rule_sweep_ratios": f.get("multi_rule"), "matched_same_table_siblings": f.get("matched_siblings"),
                              "sibling_majority_family": consensus_of(f),
                              "stage_scan": ({k: f["stage_scan"].get(k) for k in ("label", "main_block", "k", "n_stages", "steps")} if f.get("stage_scan") else None)}
                             if f.get("multi_rule") or f.get("matched_siblings") or f.get("stage_scan") else None),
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
                "burst_time_ratio": f.get("burst_time_ratio"),
                "near_halt": f.get("near_halt"),
                "unary_list": f.get("unary_list"),
                "long_run": f.get("long_run"),
                # summaries only; full data in phase_level.jsonl / transition_stats.jsonl / snapshots.jsonl
                "phase_level": ({k: f["phase"].get(k) for k in ("phase_class", "phase_ratio", "stage_label", "stage_spread", "rule_label", "plateau_ratios", "main_key")} if f.get("phase") else None),
                "late_stats": ({k: f["late_stats"].get(k) for k in ("snapshot_t", "halting_visits", "late_unused", "never_used", "late_core", "late_core_states")} if f.get("late_stats") else None),
                "long_snapshots": ({"n_tokens": f["long_snapshots"].get("n_tokens"), "token_growth": f["long_snapshots"].get("token_growth"),
                                    "shape_stable": f["long_snapshots"].get("shape_stable"),
                                    "last": {k: (f["long_snapshots"].get("snapshots") or [{}])[-1].get(k) for k in ("t", "tape", "elided_runs", "total_ones")}} if f.get("long_snapshots") else None),
                "block_classes": f.get("block_classes"),
                "dominant_block_class": f.get("dominant_block_class"),
                "max_phases": f.get("max_phases"),
                "n_nested_groups": f.get("n_nested_groups"),
            },
        }
    json.dump({"meta": {"steps": 1 << logmax, "simulator": "tools_s1/sim.c", "analysis": "tools_s1/analyze.py + tools_s1/report.py",
                        "n_machines": len(out), "n_clusters": len(order),
                        "behavioural_duplicate_groups": dup_groups,
                        "sibling_groups": {"S%02d" % (i + 1): g for i, g in enumerate(sgroups)},
                        "sibling_rule": "canonical (TNF-like, mirror-normalised) transition tables differ in <= 2 of 12 entries"},
               "clusters": {cid[k]: {"key": k, "size": cnt[k], "flag": cluster_flags.get(k)} for k in order},
               "machines": out},
              open(adir + "/clusters.json", "w"), indent=1)

    with open(adir + "/machines.tsv", "w") as tf:
        tf.write("id\tmachine\tfamily\tcluster\tgrowth\talpha\twidth\tsteps\tside\tstructure\tdyn\ttransfer_ratio\tcoarse_dyn\tsibling_group\tdominant_block_class\tflag\n")
        for m in sorted(feats, key=lambda m: idx.get(m, 0)):
            f = feats[m]
            tr = f["dynf"].get("transfer") or {}
            tf.write("\t".join(str(x) for x in [f["id"], m, f["family"], cid[f["ckey"]], f.get("gbin"), f.get("alpha"),
                                                f.get("final_width"), f["steps"], f.get("side"), f.get("sub"), f["dynf"]["dyn"],
                                                tr.get("ratio_exp", ""), f["dynf"].get("coarse_dyn") or "", sib_of.get(m, ""),
                                                f.get("dominant_block_class") or "", (f.get("cryptid_flag") or "")[:60]]) + "\n")
    hyp = {}
    try:
        hyp = json.load(open(adir + "/cluster_hypotheses.json"))
    except FileNotFoundError:
        pass
    L = []
    L.append("# BB(6) holdout triage clusters (s1-triage)\n")
    L.append("Generated by `tools_s1/report.py` from a direct simulation of every machine in `holdout.txt` for "
             "2^%d = %d steps (`tools_s1/sim.c`); the %d machines in the log/linear/super-sqrt growth bins of the first pass were re-run to 2^31 steps and their features come from that run (`steps` field per machine). Sweep-level dynamics come from `tools_s1/trace.c` + `tools_s1/trace_analyze.py` (2000 sweep-end events after step 2^22). **Heuristic triage, not proofs.** Growth exponent alpha is the "
             "slope of log(width) vs log(t) over the second half of the power-of-two checkpoints. Tape snapshots use greedy "
             "macro-compression (blocks up to 12 symbols, `(blk)^n`); `recL`/`recR` = the tape at the first new left/right "
             "record after the last checkpoints, `head` = head offset from the left end of the visited region; `[...]^k` = second-level repetition of a token group.\n" % (logmax, 1 << logmax, sum(1 for f in feats.values() if f["steps"] > (1 << logmax))))
    L.append("Cluster key = `family | growth | side | structure` (`*` = merged because the subgroup had < 4 machines); families are assigned from the sweep-level dynamics label first, then growth/structure (see the family table); `side`: 1side = >97% of the extension on one side, skew = >85%, "
             "2side otherwise. Structure is from the final tape: `regular-exponents` = all big exponents nearly equal (bouncer-like), "
             "`one-big-block` = a single block with exponent >= 16, `few-counters` = 2-4 distinct big exponents, `many-irregular-exponents` = >4 unrelated exponents (unary lists / multi-counters), "
             "`irregular` = >25% of the tape not covered by repeated blocks (binary-counter-like or chaotic).\n")
    L.append("## Families\n")
    L.append("| family | size | description |\n|---|---|---|")
    for fam in sorted(FAMILY_TXT):
        L.append("| %s | %d | %s |" % (fam, sum(1 for f in feats.values() if f["family"] == fam), FAMILY_TXT[fam][0]))
    L.append("")
    lsf = [(m, f) for m, f in feats.items() if f.get("long_snapshots")]
    if lsf:
        L.append("### Long-time structure check (macro-sim snapshots at 2^30, 2^32, 2^34, 2^36)\n")
        L.append("Independent of the 2^28-2^31 features used for the families. `tokens@2^36` = number of tokens of the block-compressed tape; "
                 "`token growth` = exponent of the token count vs t over 2^30..2^36 (≈0: fixed register structure; >0.3: the description itself grows, e.g. a growing list); "
                 "`stable shape` = same sequence of big-token base blocks at 2^32, 2^34, 2^36. Only tapes with <= 400 runs per side are fully described.\n")
        L.append("| family | n | fully described | median tokens@2^36 | median token growth | token growth < 0.05 | token growth > 0.3 | stable shape |\n|---|---|---|---|---|---|---|---|")
        for fam in sorted(FAMILY_TXT):
            sel = [f["long_snapshots"] for m, f in lsf if f["family"] == fam]
            if not sel:
                continue
            nt = sorted(x["n_tokens"][-1] for x in sel)
            tg = sorted(x.get("token_growth") for x in sel if x.get("token_growth") is not None)
            L.append("| %s | %d | %d | %d | %s | %d | %d | %d |" % (fam, len(sel), sum(1 for x in sel if not x.get("any_elided")), nt[len(nt) // 2], ("%.2f" % tg[len(tg) // 2]) if tg else "-",
                                                         sum(1 for x in tg if x < 0.05), sum(1 for x in tg if x > 0.3), sum(1 for x in sel if x.get("shape_stable"))))
        L.append("")
    L.append("## Clusters\n")
    L.append("| cluster | size | key | hypothesis (short) |\n|---|---|---|---|")
    for k in order:
        kk = k.split("|")
        h = (hyp.get(k) or hyp.get("|".join(kk[1:4])) or {}).get("short", "") or FAMILY_TXT[kk[0]][0]
        L.append("| %s | %d | `%s` | %s |" % (cid[k], cnt[k], k, h))
    L.append("")
    L.append("## Caveats (read before relying on a label)\n")
    L.append("- Family features are measured on a finite window (2^28 or 2^31 steps; traces up to 2^31-2^32; long-run counts, snapshots and halting-state entries to 2^36). Machines can change regime later: e.g. 155226 runs a deterministic countdown for ~1.4e10 steps and then *refills* it, and 9129's halting state is silent from t=612,167 to beyond 2^33 and then entered again at 4.7e10 (see `deep_dives.md`).")
    L.append("- Thresholds (growth bins, 97%%/85%% one-sidedness, exponent classes, transfer-rule coverage) are hand-chosen. Cross-checks: all three known Cryptids land in the Collatz-like family with their published ratios; sibling machines (tables differing in <= 2 transitions) fall in the same family in %d of %d sibling pairs; 52/58 Collatz-like ratios are reproduced when tracing starts 16x later." % (sum(1 for a, b, d in sedges if feats[a]["family"] == feats[b]["family"]), len(sedges)))
    L.append("- 'Collatz-like' = a sweep-level or macro-level transfer with a non-integer ratio. It is a *signature* shared by known Cryptids, not a proof that a machine is a Cryptid; conversely, Cryptids with other mechanisms will not be flagged.")
    L.append("- Known-Cryptid matching only covers machines named in sligocki/busy-beaver and nickdrozd/busy-beaver-stuff (wiki.bbchallenge.org was unreachable from this session), so unknown-to-us Cryptids are flagged only through the Collatz-like signatures.")
    L.append("- The sweep-level transfer ratio is measured in exponent units; when blocks of different lengths exchange material the cell-unit ratio can be non-integer while the exponent ratio is an integer (the 14 phase-level Collatz-like machines were all of this kind). The phase-level check covers this for the traced families only.")
    L.append("- Behavioural duplicates / identical macro sequences are empirical observations, not equivalence proofs. Same-table groups are exact (table comparison), but members start in different states and no pair reaches a common configuration within 2^26 steps (`tools_s1/merge.c`), so they are not known to be equivalent.")
    nlong = sum(1 for f in feats.values() if f.get("long_run"))
    nch = sum(1 for f in feats.values() if f.get("long_run") and f["long_run"].get("alpha_long") is not None and f.get("alpha") is not None
              and abs(f["long_run"]["alpha_long"] - f["alpha"]) > 0.1)
    def bin_of(a):
        return "LIN" if a > 0.8 else "P0.7" if a > 0.6 else "SQRT" if a >= 0.42 else "CBRT" if a >= 0.28 else "SLOWPOW" if a >= 0.15 else "LOG/SUBLOG"
    binchg = []
    for m, f in feats.items():
        lrf = f.get("long_run")
        if lrf and lrf.get("alpha_long") is not None and f.get("gbin"):
            b2 = bin_of(lrf["alpha_long"])
            b1 = f["gbin"] if f["gbin"] not in ("LOG", "LOGB", "SUBLOG") else "LOG/SUBLOG"
            if b2 != b1:
                binchg.append((m, f, b1, b2))
    if nlong:
        lmax = min(round(math.log2(f["long_run"]["steps"])) for f in feats.values() if f.get("long_run"))
        nhalt = sum(1 for f in feats.values() if f.get("long_run") and f["long_run"].get("status") == 1)
        L.append("- Long runs: all %d machines were also run to 2^%d = %.2g steps with the validated macro simulator (`tools_s1/macrosim.c`, `analysis/long_runs.json`): **%s**. %d machines change their growth exponent by > 0.1 between the 2^28-based estimate and the [2^28, 2^%d] estimate (tag `growth-regime-change`); their growth bin is less reliable." % (
            nlong, lmax, 2.0 ** lmax, "none halted" if nhalt == 0 else "%d halted (see long_runs.json; verify before use)" % nhalt, nch, lmax))
        if binchg:
            L.append("  - machines whose growth bin would change on the [2^28, 2^%d] exponent (family assignment kept from the detailed 2^28/2^31 features): " % lmax +
                     ", ".join("`%s` %s→%s" % (f["id"], b1, b2) for m, f, b1, b2 in sorted(binchg, key=lambda x: idx.get(x[0], 0))))
        late = [(m, f) for m, f in feats.items() if f.get("long_run") and f["long_run"].get("alpha_late") is not None and (f["long_run"].get("width_cells") or 0) > 1000]
        if late:
            fam1 = sorted(f["long_run"]["alpha_late"] for m, f in late if f["family"].startswith("F1"))
            stall = [(m, f) for m, f in late if f["long_run"]["alpha_late"] < 0.05 and (f.get("alpha") or 0) > 0.3]
            pts = late[0][1]["long_run"].get("points") or []
            if fam1 and len(pts) >= 2:
                L.append("  - Late exponent (`alpha_late`, between the two longest runs 2^%d and 2^%d, machines wider than 1000 cells): growth is bursty, so this window is short; F1 (Cryptid-like) machines range from %.2f to %.2f (median %.2f). Width stalled completely (alpha_late < 0.05 after alpha > 0.3): %s." % (
                    round(math.log2(pts[-2][0])), round(math.log2(pts[-1][0])), fam1[0], fam1[-1], fam1[len(fam1) // 2],
                    ", ".join("`%s` (%d cells)" % (f["id"], f["long_run"]["width_cells"]) for m, f in stall) or "none"))
    L.append("- No HALT/NONHALT claims are made by this triage; nothing here is a certificate.\n")
    # ---- label reliability section
    if sib_summary or any(f.get("multi_rule") for f in feats.values()):
        L.append("## Label reliability checks\n")
        idl = lambda sel: ", ".join("`%s`" % f["id"] for m, f in sorted(sel, key=lambda x: idx.get(x[0], 0))) or "(none)"
        L.append("**At a glance** (per family: phase-level verdict from 2^32 shape-change traces — `collatz` = constant non-integer stage ratio, `clean` = integer ratio / steady increment / integer coordinate rule, `irregular`, `unknown` = too few stages or one running countdown; "
                 "`sibling conflict` = family differs from at least one same-table sibling in the same late regime; `multi-rule` = several frequent sweep steps with different ratios):\n")
        L.append("| family | machines | phase collatz | phase clean | phase irregular | phase unknown | sibling conflict | multi-rule |\n|---|---|---|---|---|---|---|---|")
        for fam in sorted(FAMILY_TXT):
            sel = [f for f in feats.values() if f["family"] == fam]
            pc = collections.Counter((f.get("phase") or {}).get("phase_class") for f in sel)
            nconf = sum(1 for f in sel if any(x["family"][:2] != f["family"][:2] for x in f.get("matched_siblings") or []))
            L.append("| %s | %d | %d | %d | %d | %d | %d | %d |" % (fam, len(sel), pc.get("phase-collatz", 0), pc.get("phase-clean", 0), pc.get("phase-irregular", 0),
                                                              pc.get("phase-unknown", 0) + pc.get(None, 0), nconf, sum(1 for f in sel if f.get("multi_rule"))))
        f1orig = [f for f in feats.values() if f["family"].startswith("F1") and (f.get("family0") or f["family"]).startswith("F1")]
        f1c = sum(1 for f in f1orig if (f.get("phase") or {}).get("phase_class") == "phase-collatz")
        L.append("\nReading: of F1's phase-collatz members, %d were moved into F1 *by* this check (circular); of the %d original F1 members only %d are confirmed at the phase level (incl. 2 of the 3 known Cryptids; the third, 166535, reads irregular). For most other families the phase level says little (few stages within 2^32 steps), so their labels rest on the sweep-level and structural features alone.\n" % (
            sum(1 for f in feats.values() if f["family"].startswith("F1") and not (f.get("family0") or "F1").startswith("F1")), len(f1orig), f1c))
        if sib_summary:
            S_ = sib_summary
            L.append("**Same-table siblings as a noise estimate** (`analysis/sibling_consistency.json`, `tools_s1/sibling_consistency.py`). "
                     "Members of a same-table group run the identical table from different start states. Their per-transition use counts in the late window "
                     "(between the 2^34 and 2^36 macro-sim snapshots), mapped into the reference table's state names, are compared; L1 distance < %.2f = *matched* "
                     "(the distribution is bimodal: %d of %d pairs are below 0.01, the rest spread from 0.01 to above 0.2). Matched siblings spend their late time in the same transitions "
                     "in the same proportions; this fingerprint is dominated by the main sweep loop, so it does not prove the same macro dynamics.\n" % (
                         S_["match_threshold_l1"], S_["matched_pairs"], S_["pairs_total"]))
            L.append("- Matched pairs: **%d of %d share a family (%.0f%%)**, %d do not; dynamics label equal in %d, different in %d. Unmatched pairs: %d same family, %d different. "
                     "So roughly one in seven family labels in a matched pair disagrees with an exact-table sibling in the same late regime — treat single-machine family labels as noisy, especially across the F7/F8 boundary (both are decided by tape-structure thresholds on one 2^28 snapshot)." % (
                         S_["matched_same_family"], S_["matched_pairs"], 100.0 * S_["matched_same_family"] / max(S_["matched_pairs"], 1), S_["matched_diff_family"],
                         S_["matched_same_dyn"], S_["matched_diff_dyn"], S_["unmatched_same_family"], S_["unmatched_diff_family"]))
            L.append("- Family confusions among matched pairs: " + ", ".join("%s ×%d" % kv for kv in S_["matched_family_confusions"].items()) + ".")
            if S_.get("matched_confident_contradictions"):
                L.append("- **Confident contradictions** (both siblings have a definite sweep-level label but different ones; at least one sweep-level reading is incomplete): " +
                         "; ".join("%s `%s` (%s) vs `%s` (%s)" % (c["group"], c["a"], c["a_label"], c["b"], c["b_label"]) for c in S_["matched_confident_contradictions"]) +
                         ". In T051 all three members use the same two sweep steps, (-2,+2) and (-4,+2,+1); the label follows whichever dominates the traced window, so `122390`'s F1 (×3/4) and its siblings' F6 (×1) are both partial descriptions.")
            dis = [(m, f) for m, f in feats.items() if any(x["family"][:2] != f["family"][:2] for x in f.get("matched_siblings", []))]
            L.append("- Machines whose family differs from at least one matched sibling (tag `family-differs-from-matched-sibling`) (%d): %s" % (len(dis), idl(dis)))
            alt = [(m, f) for m, f in feats.items() if consensus_of(f) and consensus_of(f) != f["family"]]
            L.append("- Strict-majority family among matched siblings differs from the machine's own family (`clusters.json` -> `label_checks.sibling_majority_family`; offered as an alternative label, families not changed) (%d): %s" % (
                len(alt), ", ".join("`%s` %s→%s" % (f["id"], f["family"][:2], consensus_of(f)[:2]) for m, f in sorted(alt, key=lambda x: idx.get(x[0], 0))) or "(none)"))
            L.append("- Rule change made from this check (12:50): machines with a genuine unary list (`1^a 0 1^b 0 ...`, analyze.py criterion) now go to F7 instead of falling through to F8 when literal_frac > 0.25 (26 moved F8→F7; T002's five siblings had literal_frac 0.205..0.373 and were split 2/3). Net effect on matched-sibling family agreement is small (+2 pairs), because the unary-list criterion has its own threshold noise (T032, T038, T040). With single-snapshot structure features F7 and F8 are not cleanly separable.")
        mr = [(m, f) for m, f in feats.items() if f.get("multi_rule")]
        if mr:
            nrule = sum(1 for f in feats.values() if f["dynf"].get("top_deltas"))
            fc = collections.Counter(f["family"][:2] for m, f in mr)
            L.append("\n**Multi-rule sweeps** (tag `multi-rule-sweeps`): %d of the %d machines with a recorded sweep rule have two or more frequent sweep-level steps (each used >= 30%% as often as the most frequent) with *different* exponent-unit transfer ratios (ratios within 5%% of each other are treated as one affine rule seen at different counter values, e.g. 64/127 and 32/63). Their `dyn` label and family describe only the most frequent step. By family: %s." % (
                len(mr), nrule, ", ".join("%s %d" % kv for kv in sorted(fc.items()))))
            def nonint(r):
                return r not in ("inf", "0") and Fraction(r).denominator > 1
            f2c = [(m, f) for m, f in mr if f["family"].startswith("F2") and any(nonint(r) for r in f["multi_rule"])]
            f6c = [(m, f) for m, f in mr if f["family"].startswith("F6") and any(r not in ("1", "0") for r in f["multi_rule"])]
            f1c = [(m, f) for m, f in mr if f["family"].startswith("F1")]
            L.append("- F2 (exponential counter) with a non-integer secondary ratio — the counter label may hide Collatz-like steps; check at phase level before attempting a counter proof (%d): %s" % (
                len(f2c), ", ".join("`%s` (%s)" % (f["id"], ",".join(f["multi_rule"])) for m, f in sorted(f2c, key=lambda x: idx.get(x[0], 0))) or "(none)"))
            L.append("- F6 (bouncer-like) with a secondary step whose ratio is not 1 — may not be a bouncer (%d): %s" % (
                len(f6c), ", ".join("`%s` (%s)" % (f["id"], ",".join(f["multi_rule"])) for m, f in sorted(f6c, key=lambda x: idx.get(x[0], 0))) or "(none)"))
            L.append("- F1 machines with several sweep ratios (%d): %s" % (len(f1c), ", ".join("`%s` (%s)" % (f["id"], ",".join(f["multi_rule"])) for m, f in sorted(f1c, key=lambda x: idx.get(x[0], 0))) or "(none)"))
        L.append("")
    # ---- triage recommendations
    def ids(sel):
        sel = sorted(sel, key=lambda x: idx.get(x[0], 0))
        return ", ".join("`%s`" % f["id"] for m, f in sel) if sel else "(none)"
    known = [(m, f) for m, f in feats.items() if (f.get("cryptid_flag") or "").startswith("KNOWN")]
    coll = [(m, f) for m, f in feats.items() if f["dynf"]["dyn"] == "collatz-like" and not (f.get("cryptid_flag") or "").startswith("KNOWN") and f["dynf"].get("robust_late_start", True)]
    mcoll = [(m, f) for m, f in feats.items() if f["dynf"].get("macro_collatz") and f["dynf"]["dyn"] != "collatz-like"]
    coll_unstable = [(m, f) for m, f in feats.items() if f["dynf"]["dyn"] == "collatz-like" and f["dynf"].get("robust_late_start") is False]
    bouncer = [(m, f) for m, f in feats.items() if f["family"] == "F6-bouncer-like"]
    provable = [(m, f) for m, f in feats.items() if any("accelerated inductive proof" in v for v in f["dynf"].get("macro_verdict", []))]
    decr = [(m, f) for m, f in feats.items() if any("strictly decreasing" in v for v in f["dynf"].get("macro_verdict", []))]
    logc = [(m, f) for m, f in feats.items() if f.get("gbin") == "LOG"]
    lin = [(m, f) for m, f in feats.items() if f.get("gbin") in ("LIN", "P0.7")]
    mult = [(m, f) for m, f in feats.items() if f["dynf"]["dyn"] == "multiplicative"]
    L.append("## Triage recommendations (heuristic)\n")
    L.append("- **Known Cryptids — skip unless you have a genuinely new idea** (%d): %s" % (len(known), ids(known)))
    L.append("- **Collatz-like at the sweep level (non-integer transfer ratio) — likely Cryptid-like, low priority** (%d): %s" % (len(coll), ids(coll)))
    L.append("  - plus machines whose sweep rule is integer/1:q but whose fitted macro configurations grow by a non-integer factor (≈3/2 etc.) — Collatz-like at the macro level (%d): %s" % (len(mcoll), ids(mcoll)))
    for kind in ("antihydra-like", "countdown-with-refills", "probviously-halting-like"):
        sel = [(m, f) for m, f in feats.items() if f["family"] == "F1-cryptid-like" and f["dynf"].get("cryptid_resemblance", "").startswith(kind)]
        if sel:
            L.append("  - resemblance (from fitted macro steps): **%s** (%d): %s" % (kind, len(sel), ids(sel)))
    L.append("  - robustness: the transfer ratio was re-measured with tracing started at step 2^26 instead of 2^22; these %d Collatz-like labels were NOT stable (treat as uncertain): %s" % (len(coll_unstable), ids(coll_unstable)))
    f1all = [(m, f) for m, f in feats.items() if f["family"].startswith("F1") and (f.get("family0") or f["family"]).startswith("F1")]
    f1o = [(m, f) for m, f in f1all if (f.get("phase") or {}).get("phase_class")]
    if f1o:
        byf = collections.defaultdict(list)
        for m, f in f1o:
            byf[f["phase"]["phase_class"]].append((m, f))
        ah = next((f for m, f in f1o if f["id"] == "9785"), None)
        known_txt = "; ".join("%s: %s (%s)" % (f["id"], f["phase"]["phase_class"], f["phase"].get("stage_label")) for m, f in f1o if (f.get("cryptid_flag") or "").startswith("KNOWN"))
        L.append("  - **Phase-level check of the F1 machines themselves** (%d of %d F1 machines that were F1 before the phase check; shape-change trace to 2^32, re-run to 2^34 with up to 20000 events for the F1/F2 machines with too few stages at 2^32): "
                 "confirmed — stage totals grow by a constant non-integer ratio (%d): %s. "
                 "**Contradicted — clean integer / additive stage growth; the sweep-level Collatz-like reading may describe only part of the dynamics, so check before skipping these** (%d): %s. "
                 "Irregular stage growth (plateaus and jumps of varying factor; consistent with residue-dependent maps but not a confirmation) (%d): %s. Too few stages to tell (%d). "
                 "Known Cryptids as calibration: %s." % (
                     len(f1o), len(f1all), len(byf["phase-collatz"]), ", ".join("`%s` (x%s%s)" % (f["id"], f["phase"]["phase_ratio"], "; from macro-sim phase events to 2^36" if f["phase"].get("source") else "") for m, f in sorted(byf["phase-collatz"], key=lambda x: idx.get(x[0], 0))) or "(none)",
                     len(byf["phase-clean"]), ", ".join("`%s` (%s)" % (f["id"], f["phase"].get("stage_label")) for m, f in sorted(byf["phase-clean"], key=lambda x: idx.get(x[0], 0))) or "(none)",
                     len(byf["phase-irregular"]), ids(byf["phase-irregular"]), len(byf["phase-unknown"]), known_txt or "(not traced)"))
    if f1all:
        doubt = []
        for m, f in f1all:
            sig = []
            if (f.get("phase") or {}).get("phase_class") == "phase-clean":
                sig.append("phase-level %s" % f["phase"].get("stage_label"))
            if f["dynf"].get("robust_late_start") is False:
                sig.append("sweep ratio unstable under a later trace start")
            ms = [x for x in f.get("matched_siblings") or [] if not x["family"].startswith("F1")]
            if ms:
                sig.append("matched same-table sibling(s) %s" % ", ".join("%s in %s" % (x["id"], x["family"][:2]) for x in ms))
            if f.get("multi_rule"):
                sig.append("several sweep ratios (%s)" % ",".join(f["multi_rule"]))
            if (f.get("phase") or {}).get("phase_class") == "phase-collatz":
                continue      # confirmed at phase level: the other signals are weaker
            if sig:
                nsig = len(sig)
                sl = (f.get("stage_scan") or {}).get("label", "")
                if sl.startswith("collatz-ratio"):
                    sig.append("BUT the stage scan to 2^36 finds %s (supports F1)" % sl)
                doubt.append((nsig, m, f, sig))
        doubt.sort(key=lambda x: (-x[0], idx.get(x[1], 0)))
        L.append("  - **F1 labels with independent doubt signals** (not confirmed at the phase level; each signal is a separate check — the more signals, the less the 'Cryptid-like, skip' advice should be trusted) (%d): %s" % (
            len(doubt), "; ".join("`%s` (%s)" % (f["id"], "; ".join(sig)) for n, m, f, sig in doubt) or "(none)"))
    L.append("  - of all traced machines, those whose fitted macro map has a side counter that strictly decreases every macro step (fate decided when it runs out; 'probviously halting'-type — but beware: 155226 refills its counter when it runs out, see deep_dives.md) (%d): %s" % (len(decr), ids(decr)))
    L.append("- **Exact macro maps with non-decreasing side counters — best candidates for accelerated inductive (rule-based) non-halting proofs** (%d): %s" % (len(provable), ids(provable)))
    L.append("- **Multiplicative transfer (integer ratio >= 2; exponential counters) — candidates for rule-based proofs / counter deciders** (%d): %s" % (len(mult), ids(mult)))
    def ncr(f):
        trc = f["dynf"].get("transfer") or {}
        return bool(trc.get("ratio_cells")) and "/" in str(trc["ratio_cells"]) and "/" not in str(trc.get("ratio_exp", ""))
    pre2 = [(m, f) for m, f in feats.items() if (f.get("family0") or f["family"]).startswith("F2") and (f["dynf"].get("transfer") or {}).get("ratio_cells")]
    if pre2:
        a = [(m, f) for m, f in pre2 if ncr(f)]
        b = [(m, f) for m, f in pre2 if "/" not in str(f["dynf"]["transfer"]["ratio_cells"])]     # integer cell ratio
        rest = sorted([(m, f) for m, f in a if f["family"].startswith("F2")], key=lambda x: idx.get(x[0], 0))
        L.append("  - **Integer block ratio but NON-integer cell ratio** (blocks of different lengths, e.g. 175628: 2-cell blocks x3 = 3/2 in cells): of the machines labelled F2 before the phase checks, "
                 "%d of %d with a non-integer cell ratio were moved to F1 by the phase-level / stage checks, against %d of %d with an integer cell ratio (the rest have a non-integer block ratio too). "
                 "When the transfer runs over the whole counter once per stage, the stage ratio is that cell ratio and the rounding must depend on a residue; so the association is expected (the stage checks measure cells), not an independent confirmation — but it makes the cell ratio a cheap first flag. "
                 "**Remaining F2 machines with a non-integer cell ratio — Collatz-like candidates until a stage check says otherwise** (tag `non-integer-cell-ratio`; transfer share of top deltas in brackets) (%d): %s" % (
                     sum(1 for m, f in a if f["family"].startswith("F1")), len(a), sum(1 for m, f in b if f["family"].startswith("F1")), len(b),
                     len(rest), ", ".join("`%s` (%s, %.2f)" % (f["id"], f["dynf"]["transfer"]["ratio_cells"], f["dynf"]["transfer"].get("frac") or 0) for m, f in rest) or "(none)"))
    phs = [(m, f) for m, f in feats.items() if (f.get("phase") or {}).get("phase_class")]
    if phs:
        byc = collections.defaultdict(list)
        for m, f in phs:
            byc[f["phase"]["phase_class"]].append((m, f))
        famc = collections.Counter((f.get("family0") or f["family"])[:2] for m, f in phs)
        resid = sorted([(m, f) for m, f in byc["phase-clean"] if (f["phase"].get("rule_label") or "").startswith("rule-") and "/" in f["phase"]["rule_label"]],
                       key=lambda x: idx.get(x[0], 0))
        L.append("  - **Phase-level check** (%d machines traced: %s by their pre-check family; shape-change trace to 2^32 — re-run to 2^34 / 20000 events for the 73 F1+F2 machines with too few stages at 2^32, which gave a verdict for only 6 (all irregular); per-machine `steps` and `n_events` in `analysis/phase_level.jsonl`; %d records instead come from macro-sim phase events at longer range, field `source`: %s): growth of the counters between successive runs of the main sweep rule. "
                 "**Collatz-like at the phase level** — stage totals grow by a constant non-integer ratio, stable to < 1.5%% (moved to F1 when the sweep rule is a clean integer transfer or the main shape is exact) (%d): %s. "
                 "Clean (constant integer ratio / increment, or an integer-slope rule on a coordinate, e.g. 15252 x0' = 2 x0 + 14) (%d): %s. "
                 "**Irregular** (plateaus + jumps of varying factor; F2 label unverified, e.g. 25239, 279) (%d): %s. Too few stages in 2^32 steps to tell (%d). "
                 "Correction (13:35): an 'additive' label on per-configuration totals is no longer accepted while a countdown is running in the window (successive configurations are then steps of one rule run, e.g. 149506's x0 -20 / x1 +28 = its 7/5 transfer) or with fewer than 8 configurations, and the tolerance is max(5%%, 1); this removed 37 of the earlier 52 'clean' labels (16 of the 24 F2 phase-clean machines). "
                 "Clean totals but a NON-integer residue-dependent coordinate rule (Collatz-flavoured; do not treat as clean counters) (%d): %s." % (
                     len(phs), ", ".join("%s %d" % kv for kv in sorted(famc.items())),
                     sum(1 for m, f in phs if f["phase"].get("source")), ", ".join("`%s`" % f["id"] for m, f in sorted(phs, key=lambda x: idx.get(x[0], 0)) if f["phase"].get("source")) or "(none)",
                     len(byc["phase-collatz"]), ", ".join("`%s` (x%s%s)" % (f["id"], f["phase"]["phase_ratio"], "" if f["family"].startswith("F1") else "; NOT moved: coarse shape key, %s" % f["family"][:2]) for m, f in sorted(byc["phase-collatz"], key=lambda x: idx.get(x[0], 0))) or "(none)",
                     len(byc["phase-clean"]), ids(byc["phase-clean"]), len(byc["phase-irregular"]), ids(byc["phase-irregular"]), len(byc["phase-unknown"]),
                     len(resid), ", ".join("`%s` (%s)" % (f["id"], f["phase"].get("rule_label")) for m, f in resid) or "(none)"))
    pmac = [(m, f) for m, f in feats.items() if f.get("phase_macro")]
    if pmac:
        tab = collections.Counter(((f.get("family0") or f["family"])[:2], f["phase_macro"]["phase_class"]) for m, f in pmac)
        fams = sorted({k[0] for k in tab})
        cls = ("phase-collatz", "phase-clean", "phase-irregular", "phase-unknown")
        mcoll = sorted([(m, f) for m, f in pmac if f["phase_macro"]["phase_class"] == "phase-collatz"], key=lambda x: idx.get(x[0], 0))
        def mc_txt(m, f):
            ph = f.get("phase") or {}
            used = ph.get("source", "").startswith("macrosim") and ph.get("phase_class") == "phase-collatz"
            if not used:
                return "`%s` (x%s; %s; not used)" % (f["id"], f["phase_macro"].get("phase_ratio"), (f.get("family0") or f["family"])[:2])
            return "`%s` (x%s; %s; re-checked at its natural block size — %s%s -> merged into phase_level.jsonl, family now %s%s)" % (
                f["id"], f["phase_macro"].get("phase_ratio"), (f.get("family0") or f["family"])[:2], ph.get("note", ""),
                "; exact stage map `%s`" % ph["stage_map"] if ph.get("stage_map") else "", f["family"][:2],
                "" if f["family"].startswith("F1") else " (coarse shape key and no multiplicative sweep rule: not moved)")
        L.append("  - **Macro-sim phase events for the %d machines with no direct-trace stage verdict** (`analysis/phase_macro.jsonl`; `tools_s1/macro_phase_batch.sh`, MACROSIM_PHASE to 2^36, block size chosen per machine by the macro simulator from 1-12): "
                 "by pre-check family — %s. "
                 "These verdicts are **supplementary and NOT used for families or sub-clusters**: the totals are quantised to the block size, which can break 'additive' detection (spurious irregular) and the coordinate rules; all %d macro 'clean' verdicts are additive totals (consistent with t ~ w^2 sweepers, not evidence of a clean counter). "
                 "Non-integer stage ratio (%d): %s." % (
                     len(pmac), "; ".join("%s: %s" % (fam, " / ".join("%d %s" % (tab[(fam, c)], c[6:]) for c in cls if tab[(fam, c)])) for fam in fams),
                     sum(1 for m, f in pmac if f["phase_macro"]["phase_class"] == "phase-clean"),
                     len(mcoll), "; ".join(mc_txt(m, f) for m, f in mcoll) or "(none)"))
    ssc = [(m, f) for m, f in feats.items() if f.get("stage_scan") and f["stage_scan"].get("label")]
    if ssc:
        def scls(lab):
            for pre, c in (("collatz-ratio", "collatz"), ("clean-x", "clean-x"), ("clean-ratio", "other-const-ratio"), ("additive", "additive"),
                           ("bounded", "bounded"), ("irregular", "irregular"), ("few-stages", "few-stages"), ("smooth", "smooth")):
                if lab.startswith(pre):
                    return c
            return "other"
        cl_order = ("collatz", "clean-x", "other-const-ratio", "additive", "bounded", "irregular", "smooth", "few-stages", "other")
        tab = collections.Counter(((f.get("family0") or f["family"])[:2], scls(f["stage_scan"]["label"])) for m, f in ssc)
        fams = sorted({k[0] for k in tab})
        pc = [(m, f) for m, f in ssc if (f.get("phase") or {}).get("phase_class") == "phase-collatz"]
        agree = [(m, f) for m, f in pc if scls(f["stage_scan"]["label"]) == "collatz"]
        dis = sorted([(m, f) for m, f in pc if scls(f["stage_scan"]["label"]) != "collatz"], key=lambda x: idx.get(x[0], 0))
        new = sorted([(m, f) for m, f in ssc if scls(f["stage_scan"]["label"]) == "collatz" and (f.get("phase") or {}).get("phase_class") != "phase-collatz"],
                     key=lambda x: idx.get(x[0], 0))
        newf1 = [(m, f) for m, f in new if f["family"].startswith("F1")]
        newo = [(m, f) for m, f in new if not f["family"].startswith("F1")]
        L.append("  - **Shape-key-free stage scan** (`analysis/stage_scan.jsonl`, `tools_s1/stage_scan.py` on compact macro-sim phase events to 2^36, %d machines%s; "
                 "stage = plateau of the LARGEST run's count, blocks compared both raw and by rotation class (a phase-shifted copy of the same periodic block counts as the same run; field `blocking`), so a changing auxiliary structure no longer fragments the key; calibrated at 2^34: 7/7 known x3/2 machines found, 18397's x4/3 found, 0/14 false): "
                 "by pre-check family — %s. "
                 "Agreement with the phase-level check: %d of %d phase-collatz machines are collatz-ratio here; the others (%d): %s. "
                 "Non-integer stage ratio here, not phase-collatz in `phase_level.jsonl`, already F1 — extra support for the F1 label (%d): %s. "
                 "**Non-integer stage ratio here, NOT F1 — new Collatz-like candidates, unverified (block counts are k-quantised unless `exact`)** (%d): %s. "
                 "Scan verdicts do not set families by themselves: a candidate outside F1 is re-run at longer range and merged into `phase_level.jsonl` only if the ratio holds (done so far: %s)." % (
                     len(ssc), (lambda lg: "; %d F2 machines re-run further (150 s each, reaching 2^%d..2^%d; field `batch`) — no new non-integer ratio among them" % (
                         len(lg), min(lg), max(lg)) if lg else "")([(f["stage_scan"].get("steps") or 1).bit_length() - 1 for m, f in ssc if f["stage_scan"].get("batch")]),
                     "; ".join("%s: %s" % (fam, " / ".join("%d %s" % (tab[(fam, c)], c) for c in cl_order if tab[(fam, c)])) for fam in fams),
                     len(agree), len(pc), len(dis), ", ".join("`%s` (%s)" % (f["id"], f["stage_scan"]["label"]) for m, f in dis) or "(none)",
                     len(newf1), ids(newf1),
                     len(newo), ", ".join("`%s` (%s, %s; block %s, k=%s%s)" % (f["id"], f["stage_scan"]["label"], f["family"][:2],
                                                                        f["stage_scan"].get("main_block"), f["stage_scan"].get("k"),
                                                                        ", exact" if f["stage_scan"].get("exact") else "") for m, f in newo) or "(none)",
                     ", ".join("`%s`" % f["id"] for m, f in sorted(ssc, key=lambda x: idx.get(x[0], 0)) if "stage_scan" in ((f.get("phase") or {}).get("source") or "")) or "(none)"))
    L.append("- **Bouncer-like family F6 (additive or 1:1 sweep dynamics, or all big exponents equal) — try bouncer deciders with longer macro blocks / more segments** (%d): %s" % (len(bouncer), ids(bouncer)))
    rare1 = [(m, f) for m, f in feats.items() if f.get("near_halt") and f["near_halt"]["visits_to_halting_state"] <= 20
             and f["near_halt"]["distinct_local_contexts"] == 1]
    rare2 = [(m, f) for m, f in feats.items() if f.get("near_halt") and f["near_halt"]["visits_to_halting_state"] <= 20
             and f["near_halt"]["distinct_local_contexts"] > 1]
    L.append("- **Rare near-halt machines: the state holding the halting transition is entered <= 20 times in 2^29 steps, always in the SAME local tape context** — the whole halting question reduces to 'is that state only ever entered in this context?'; candidates for a halting-context invariant proof (and the big sibling groups S01-S03 are all of this kind; members differ only in the rarely-used state) (%d): %s" % (len(rare1), ids(rare1)))
    rcm = [(m, f) for m, f in rare1 if f.get("rare_ctx")]
    if rcm:
        one = [(m, f) for m, f in rcm if f["rare_ctx"]["single_context"]]
        outer = [(m, f) for m, f in rcm if not f["rare_ctx"]["single_context"] and f["rare_ctx"].get("single_radius", 0) >= 5]
        more = [(m, f) for m, f in rcm if not f["rare_ctx"]["single_context"] and f["rare_ctx"].get("single_radius", 0) < 5]
        def late_txt(f):
            fs = f["rare_ctx"].get("first_seen") or {}
            late = [t for t in fs.values() if t > 2 ** 31]
            return "; variant first seen at t=%.3g > 2^31" % min(late) if late else ""
        L.append("  - **Checked to 2^%d by direct simulation of every entry** (`analysis/rare_contexts_2e36.jsonl`, 6 cells either side of the head + state entered): exactly one entry context for %d of %d: %s. "
                 "Single context within 5 cells but two variants differing only in the outermost cell (6 cells from the head; invisible to the earlier 4-cell window, so not new behaviour by itself) (%d): %s. "
                 "Context varies within 5 cells (%d): %s. Caveat: a single local context is evidence for a halting-context invariant, not a proof — a proof must show the state is never entered with the halting symbol under the head." % (
            round(math.log2(min(f["rare_ctx"]["steps"] for m, f in rcm))), len(one), len(rcm),
            ", ".join("`%s` (%d entries)" % (f["id"], f["rare_ctx"]["n_entries"]) for m, f in sorted(one, key=lambda x: idx.get(x[0], 0))),
            len(outer), ", ".join("`%s` (%d entries%s)" % (f["id"], f["rare_ctx"]["n_entries"], late_txt(f)) for m, f in sorted(outer, key=lambda x: idx.get(x[0], 0))) or "(none)",
            len(more), ", ".join("`%s` (%d contexts, single within %d)" % (f["id"], f["rare_ctx"]["n_contexts"], f["rare_ctx"].get("single_radius", 0)) for m, f in sorted(more, key=lambda x: idx.get(x[0], 0))) or "(none)"))
    L.append("- Rare near-halt machines with several entry contexts (%d): %s" % (len(rare2), ids(rare2)))
    silent = sorted([(f["near_halt"]["within_steps"] / max(f["near_halt"]["silent_since"], 1), m, f) for m, f in feats.items()
                     if f.get("near_halt") and f["near_halt"]["visits_to_halting_state"] <= 20], key=lambda x: -x[0])
    silent = [(m, f) for r, m, f in silent if r >= 100]
    def visits_txt(i):
        m = next((m for m, f in feats.items() if f["id"] == i), None)
        ls = (feats[m].get("late_stats") or {}) if m else {}
        hv = (ls.get("halting_visits") or [{}])[0]
        return "%s: %s entries by 2^36, last at t=%s" % (i, (hv.get("visits") or ["?"])[-1], hv.get("last_visit", "?"))
    L.append("  - of these, halting state silent for >= 100x its last visit time (last visit at t, no visit up to 2^29 >= 100 t) (%d): %s. "
             "**Silence is not permanent**: 9129 entered F at t=40,900 and 612,167, then not up to 2^33 = 8.6e9, but again at t≈4.74e10 (exact counts from the 2^36 macro run; %s; %s). "
             "The rare transition into the halting state keeps firing at rapidly growing intervals, so the halting question for these machines is whether one of these ever-rarer entries happens in a different context — a Cryptid-like structure, not a transient." % (
                 len(silent), ids(silent), visits_txt("9129"), visits_txt("13768")))
    lsm = [(m, f) for m, f in feats.items() if f.get("late_stats")]
    if lsm:
        t0 = min(f["late_stats"]["snapshot_t"][0] for m, f in lsm)
        t1 = min(f["late_stats"]["t"] for m, f in lsm)
        w0, w1 = round(math.log2(t0)), round(math.log2(t1))
        sil = [(m, f) for m, f in lsm if any(h["visits_in_window"] == 0 for h in f["late_stats"]["halting_visits"])]
        spa = [(m, f) for m, f in lsm if (m, f) not in sil and any(h["visit_exponent"] is not None and h["visit_exponent"] < 0.3 for h in f["late_stats"]["halting_visits"])]
        main_loop = [(m, f) for m, f in lsm if all((h["visit_exponent"] or 0) >= 0.9 for h in f["late_stats"]["halting_visits"]) and f["late_stats"]["halting_visits"]]
        L.append("- **Halting-state entries up to 2^%d (exact counts from the macro simulator, `analysis/transition_stats.jsonl`)**. Entries to the state holding the halting transition = uses of that state's other transition. "
                 "Halting state **never entered in (2^%d, 2^%d]** (%d): %s." % (w1, w0, w1, len(sil), ", ".join(
                     "`%s` (last t=%d)" % (f["id"], min(h["last_visit"] for h in f["late_stats"]["halting_visits"] if h["visits_in_window"] == 0))
                     for m, f in sorted(sil, key=lambda x: idx.get(x[0], 0))) or "(none)"))
        L.append("  - entered, but sparsely (entries grow slower than t^0.3 over the window) (%d): %s" % (len(spa), ids(spa)))
        L.append("  - entered in the main loop (entries grow like t^>=0.9; halting depends on which symbol is under the head at those entries) — %d machines." % len(main_loop))
        r1 = [(m, f) for m, f in rare1 if f.get("late_stats")]
        newv = [(m, f) for m, f in r1 if sum(h["visits"][-1] for h in f["late_stats"]["halting_visits"]) > f["near_halt"]["visits_to_halting_state"]]
        def nb(f):
            c = f["late_stats"].get("halting_entry_block_contexts") or {}
            return c.get("new_after_first_snapshot")
        L.append("  - of the %d single-context rare near-halt machines, %d have more entries by 2^%d than by 2^29: %s. (n new) = block-level entry contexts (entry state, side, %s-cell block) first seen after 2^%d; block alignment varies, so a new block context is not necessarily a new cell-level context." % (
            len(r1), len(newv), w1, ", ".join("`%s` (%d→%d; %s new)" % (f["id"], f["near_halt"]["visits_to_halting_state"], sum(h["visits"][-1] for h in f["late_stats"]["halting_visits"]), nb(f))
                                               for m, f in sorted(newv, key=lambda x: idx.get(x[0], 0))) or "(none)", "k", w0))
    if stg["groups"]:
        same_f = sum(1 for g in stg["groups"] for a, b in itertools.combinations([byid[x["id"]] for x in g["members"] if x["id"] in byid], 2)
                     if feats[a]["family"] == feats[b]["family"])
        npairs = sum(len(g["members"]) * (len(g["members"]) - 1) // 2 for g in stg["groups"])
        L.append("- **Same-table groups (exact, `analysis/same_table_groups.json`)**: %d machines (%d groups) share their full transition table — including the halting transitions — with at least one other holdout, up to state renaming and L/R mirror; they differ only in the start state. The 608 holdouts are only **%d distinct tables**. A start-independent invariant (closed tape language / CTL-style certificate) for a table that contains all its members' initial configurations settles the whole group. %d of %d member pairs are in the same behaviour family (different start states can lead to different long-run behaviour). Sizes: %s. See the table below." % (
            stg["n_machines"], stg["n_groups"], stg["n_distinct_tables"], same_f, npairs,
            ", ".join("%d×%d" % (k, v) for k, v in sorted(collections.Counter(len(g["members"]) for g in stg["groups"]).items(), reverse=True))))
    L.append("- **Big sibling groups (one technique may settle the whole group)**: see the sibling table below (S01-S03 are 15/14/14 F7 machines).")
    nfit = sum(1 for f in feats.values() if f["dynf"].get("macro_fit"))
    exact = [(m, f) for m, f in feats.items() if (f["dynf"].get("macro_fit") or {}).get("exact_frac", 0) >= 0.99]
    L.append("- Macro-map fitting: %d transfer-rule machines had >= 8 macro steps observed; %d have a fitted per-residue affine macro map that is exact on >= 99%% of observed steps: %s (see `dynamics.md`; empirical fits, not proofs)." % (nfit, len(exact), ids(exact)))
    L.append("- **Clean log growth (constant cells per doubling of time; binary-counter-like) — try counter-specific methods (FAR/CPS with larger windows, carry-rule induction)** (%d): %s" % (len(logc), ids(logc)))
    L.append("- **Near-linear / super-sqrt drift (translated engine leaving a trail) — try translated-cycler/shift-overflow style arguments with acceleration** (%d): %s" % (len(lin), ids(lin)))
    L.append("")
    crypt = [(m, f) for m, f in feats.items() if f.get("cryptid_flag")]
    if crypt:
        L.append("## Cryptid flags\n")
        for m, f in sorted(crypt, key=lambda x: idx.get(x[0], 0)):
            L.append("- `%s` (id %s, %s): %s" % (m, f["id"], cid[f["ckey"]], f["cryptid_flag"]))
        L.append("")
    if stg["groups"]:
        L.append("## Same-table groups (identical tables, different start state)\n")
        L.append("Exact table comparison (no simulation). `start` = the member's start state in the reference table. %d groups, %d machines, %d distinct tables among the 608 holdouts.\n" % (
            stg["n_groups"], stg["n_machines"], stg["n_distinct_tables"]))
        L.append("| group | reference table | members (start state) | families |\n|---|---|---|---|")
        for gi, g in enumerate(stg["groups"]):
            fams = collections.Counter(feats[byid[x["id"]]]["family"][:2] for x in g["members"] if x["id"] in byid)
            L.append("| T%03d | `%s` | %s | %s |" % (gi + 1, g["reference_table"], " ".join("`%s`(%s%s)" % (x["id"], x["start_state_in_reference"], ",mirror" if x["mirrored"] else "") for x in g["members"]),
                                                 ", ".join("%s×%d" % kv for kv in fams.most_common())))
        L.append("")
    if sgroups:
        L.append("## Sibling groups (transition tables differ in <= 2 entries)\n")
        same = sum(1 for a, b, d in sedges if feats[a]["family"] == feats[b]["family"])
        L.append("%d machines are in %d sibling groups; %d of %d sibling edges join machines of the same family "
                 "(independent consistency check of the behavioural families). Siblings probably share a proof technique.\n" % (
                     sum(len(g) for g in sgroups), len(sgroups), same, len(sedges)))
        L.append("| group | size | families | members |\n|---|---|---|---|")
        for i, g in enumerate(sgroups):
            fams = collections.Counter(feats[m]["family"] for m in g)
            L.append("| S%02d | %d | %s | %s |" % (i + 1, len(g), ", ".join("%s ×%d" % kv for kv in fams.most_common()),
                                               " ".join("`%s`" % feats[m]["id"] for m in sorted(g, key=lambda m: idx.get(m, 0)))))
        L.append("")
    try:
        cg = json.load(open(adir + "/core_groups.json"))
    except FileNotFoundError:
        cg = None
    if cg:
        id2m = {f["id"]: m for m, f in feats.items()}
        L.append("## Core-equivalent groups\n")
        L.append("Machines that agree on every transition used more than 1000 times in 2^28 steps (rarely used transitions masked): "
                 "their long-run behaviour is driven by the same core table; members differ only in rarely used transitions "
                 "(typically the halting state's other transition). %d groups, %d machines. A proof for the core plus a check of the "
                 "rare excursions would settle a whole group.\n" % (len(cg["groups"]), sum(len(g) for g in cg["groups"])))
        L.append("| size | families | members |\n|---|---|---|")
        for g in cg["groups"]:
            fams = collections.Counter(feats[id2m[i]]["family"] for i in g if i in id2m)
            L.append("| %d | %s | %s |" % (len(g), ", ".join("%s ×%d" % kv for kv in fams.most_common()), " ".join("`%s`" % i for i in g)))
        L.append("")
    try:
        lcg = json.load(open(adir + "/late_core_groups.json"))
    except FileNotFoundError:
        lcg = None
    if lcg and lcg.get("groups"):
        # groups that are exactly same-table groups are listed there; keep only those where masking matters
        stsets = {frozenset(x["id"] for x in g["members"]) for g in stg["groups"]}
        nall = len(lcg["groups"])
        lcg = dict(lcg, groups=[g for g in lcg["groups"] if frozenset(g["members"]) not in stsets])
    if lcg and lcg.get("groups"):
        id2m = {f["id"]: m for m, f in feats.items()}
        w = lcg.get("window") or [None, None]
        L.append("## Late-core groups\n")
        L.append("Machines whose tables agree, up to state renaming and L/R mirror, on every transition actually used in the late window "
                 "(2^%s, 2^%s] (exact use counts from the macro simulator; halting, never-used and transient-only transitions masked). "
                 "Members run the same table in the long run, but from different configurations, so this is a hint for sharing a proof technique, not an equivalence. "
                 "Of %d such groups, those that are exactly a same-table group (identical full tables) are omitted here; %d groups, %d machines remain: these share their late table only because transient-only or never-used transitions are masked.\n" % (
                     round(math.log2(w[0])) if w[0] else "?", round(math.log2(w[1])) if w[1] else "?", nall,
                     len(lcg["groups"]), sum(len(g["members"]) for g in lcg["groups"])))
        L.append("| size | core states | families | late core (canonical) | members |\n|---|---|---|---|---|")
        for g in lcg["groups"]:
            fams = collections.Counter(feats[id2m[i]]["family"] for i in g["members"] if i in id2m)
            L.append("| %d | %d | %s | `%s` | %s |" % (len(g["members"]), g["states"], ", ".join("%s ×%d" % kv for kv in fams.most_common()),
                                                     g["late_core_canon"], " ".join("`%s`" % i for i in g["members"])))
        L.append("")
    if dup_groups:
        L.append("## Behavioural duplicate groups\n")
        L.append("Machines with identical width trajectory and identical final tape statistics (likely the same "
                 "behaviour on the reachable part of the table; one proof may cover the group):\n")
        for g in dup_groups:
            L.append("- " + ", ".join("`%s` (%s)" % (m, feats[m]["id"]) for m in g))
        L.append("")
    prev_fam = None
    for k in order:
        members = [(m, f) for m, f in feats.items() if f["ckey"] == k]
        fam0 = k.split("|")[0]
        if fam0 != prev_fam:
            prev_fam = fam0
            nfam = sum(1 for f in feats.values() if f["family"] == fam0)
            L.append("# Family %s — %s (%d machines)\n" % (fam0, FAMILY_TXT[fam0][0], nfam))
            L.append(FAMILY_TXT[fam0][1] + "\n")
        members.sort(key=lambda x: idx.get(x[0], 0))
        fam, g, side, sub = k.split("|")
        dyn = collections.Counter(f["dynf"]["dyn"] for m, f in members).most_common(1)[0][0]
        al = [f["alpha"] for m, f in members if f.get("alpha") is not None]
        dens = [f["density"] for m, f in members if f.get("density") is not None]
        sweeps = collections.Counter(f.get("side_pattern") for m, f in members)
        L.append("## %s — `%s` (%d machines)\n" % (cid[k], k, len(members)))
        txt = GROWTH_TXT.get(g, g)
        auto = ("Growth: %s; median alpha %.2f (range %.2f–%.2f). Median tape density (fraction of 1s) %.2f. "
                "Record pattern: %s." % (txt, sorted(al)[len(al) // 2] if al else float("nan"), min(al) if al else float("nan"),
                                         max(al) if al else float("nan"), sorted(dens)[len(dens) // 2] if dens else float("nan"),
                                         ", ".join("%s ×%d" % kv for kv in sweeps.most_common())))
        hk = hyp.get(k) or hyp.get("%s|%s|%s" % (g, side, sub)) or {}
        if sub == "unary-list":
            hk = {"long": "The tape is mostly a list of unary numbers `1^a 0 1^b 0 ...` with small, varying entries (often all odd, or of the form 4k+3 / 2^k-1, e.g. 75625 `3 7 11 15 3 11 7 ...`). Hypothesis: a queue / tag-system-like process or a binary-carry ('ruler') sequence written in unary; each sweep rewrites a few entries near the active end. Worth checking whether the entry sequence follows a simple substitution rule."}
        if sub.startswith("phase-x"):
            hk = {"long": "Integer transfer at sweep level in exponent units (so first classified as exponential counters), but the stage totals grow by a constant NON-integer factor (%s, stable to < 0.3%% over 5-10 stages of a 2^32 shape-change trace). Example 65944: one block 1^N is rewritten into (011)^(N/2) and back into 1^(3N/2 + c): 3140 → 4715 → 7076 → 10622 → 15938 → 23912 → 35873 → 53813 → 80720, with parity-dependent leftovers (`1^2 0 1^2` tails). This is the x → 3x/2 (+ parity-dependent offset) structure of Antihydra-type Cryptids: whether the machine halts depends on the parity sequence of an exponentially growing number. The cell-unit sweep ratio (3/2) already hinted at this. **Likely Cryptid-like; low priority for direct proofs unless a new idea.**" % sub[len("phase-x"):]}
        if sub == "phase-irregular":
            hk = {"long": "Sweep-level rule is an integer transfer (the F2 criterion), but at the phase level (configurations at the start of each sweep-rule run, from a 2^32 shape-change trace) the growth of the counters between stages is irregular: plateaus of nearly constant total followed by jumps of varying factor (e.g. 25239: ×1.50, ×3.01, ×1.73, ×1.13, ×1.50; 279: counters shrink by ×3/4 per phase and are refilled ×3). Hypothesis: residue-dependent macro maps (division by 2 or 4 between phases) — possibly Collatz-like despite the integer sweep ratio. Treat the 'exponential counter' label as unverified."}
        elif sub == "phase-clean":
            hk = {"long": "Integer sweep-level transfer and clean phase-level growth (constant integer ratio or constant increment between stage totals over the last phases of a 2^32 shape-change trace): consistent with a genuine exponential counter. Good candidates for accelerated rule-based proofs."}
        if sub.startswith("phase-x") and not fam.startswith("F1"):
            hk = {"long": "Structurally %s, but the largest run (in the x5/4 group: the period-3 run at the left end of the tape, whose content alternates between the 011 and 001 rotation classes as the head sweeps it, e.g. 42170: 101101101101^29479 / 100100100100^29478 at 2^40) grows by a constant NON-integer factor %s per stage over 20-30 stages (stage scan / macro-sim phase events to 2^36-2^40, `analysis/stage_scan.jsonl`, records with `source` in `phase_level.jsonl`), with stage times growing by the square of that factor (t ~ w^2). An integer counter cannot keep a non-integer ratio without residue-dependent rounding, so these are Collatz-like candidates; they stay in this family because their sweep-level rule is weak (no single dominant transfer) and the counter is only part of the tape (25-37%% for the x5/4 group). Several members have identical stage values (72859 = 66704, 178401 = 139727): probably the same dynamics in different tables. Hypothesis: a Collatz-type map on one counter driving the rest of the list." % (
                FAMILY_TXT[fam][0].lower() if fam in FAMILY_TXT else fam, sub[len("phase-x"):])}
        if sub == "doubling-records":
            hk = {"long": "Record bursts (new cells) arrive at times that double almost exactly, with a constant number of new cells per burst: a clean exponential counter (each increment of a unary end-block or interior counter costs twice the previous). Typical record-time tapes: a long `1^n` block at the growing end that gains 3-5 cells per burst and a nearly frozen short interior (e.g. 14216, 70169, 97431). Should be amenable to an accelerated rule-based proof (the interior changes by a single block per burst)."}
        elif sub == "irregular-record-timing":
            hk = {"long": "Record bursts arrive at irregular time ratios (median 1.1-1.8, wide spread): not a single clean doubling counter. Possibly multi-digit counters with irregular carries, or exponential-time Collatz-like processes."}
        if sub.startswith("w-"):
            dtxt_w = {"w-1:1": "windowed coarse rule: 1:1 transfer between segments (shift-like)"}.get(sub)
            if not dtxt_w:
                if sub.startswith("w-x"):
                    dtxt_w = "windowed coarse rule: integer transfer %s (exponential-counter-like)" % sub[2:]
                elif sub.startswith("w-div"):
                    dtxt_w = "windowed coarse rule: division by %s" % sub[5:]
                else:
                    dtxt_w = "windowed coarse rule: stable NON-INTEGER average transfer ratio ≈ %s (likely Collatz-like; measured on rotation-invariant segments averaged over 24 sweep events)" % sub[2:-1]
            hk = dict(hk)
            hk["long"] = "Sub-cluster split by the windowed coarse sweep rule: " + dtxt_w + ". " + (hk.get("long") or "")
        if sub.startswith("c-"):
            dtxt_c = {"c-additive": "coarse rule: blocks only grow by constants per sweep (bouncer-like at the coarse level)",
                      "c-conservative": "coarse rule: 1:1 transfer between block segments",
                      "c-divisive": "coarse rule: ratio 1/q (division)"}.get(sub)
            if not dtxt_c:
                dtxt_c = ("coarse rule: integer transfer %s (exponential-counter-like)" % sub[2:] if not sub.endswith("?")
                          else "coarse rule: non-integer transfer %s (uncertain; possible Collatz-like)" % sub[2:])
            hk = dict(hk)
            hk["long"] = "Sub-cluster split by the coarse sweep rule: " + dtxt_c + ". " + (hk.get("long") or "")
        h = hk.get("long")
        dyns = collections.Counter(f["dynf"]["dyn"] for m, f in members)
        rat = collections.Counter((f["dynf"].get("transfer") or {}).get("ratio_exp") for m, f in members if f["dynf"]["dyn"] in ("collatz-like", "multiplicative", "divisive", "conservative"))
        mg = sorted(f["dynf"]["macro_growth"] for m, f in members if f["dynf"].get("macro_growth"))
        dtxt = "Dynamics labels: %s." % ", ".join("%s ×%d" % kv for kv in dyns.most_common())
        if rat:
            dtxt += " Transfer ratios (exponent units): %s." % ", ".join("%s ×%d" % kv for kv in rat.most_common(6))
        if mg:
            dtxt += " Median growth of the largest exponent between macro configurations: %.3f." % mg[len(mg) // 2]
        if g in ("LOG", "LOGB"):
            incs = []
            for m, f in members:
                dw = [x for x in (f.get("dw_per_doubling") or []) if x > 0]
                if dw:
                    incs.append("%s:+%d" % (f["id"], sorted(dw)[len(dw) // 2]))
            dtxt += " Median width increase per doubling of t (≈ cells per counter digit if binary): " + ", ".join(incs[:30]) + "."
        cl = cluster_flags.get(k)
        if not h:
            fh = FAMILY_TXT[k.split("|")[0]][1]
            i0 = fh.find("Hypothesis:")
            h = "(family-level; no cluster-specific hypothesis) " + (fh[i0 + len("Hypothesis:"):].strip() if i0 >= 0 else fh)
        if "*" in k:
            sub0 = collections.Counter(f["ckey0"].split("|", 1)[1] for m, f in members)
            h += " Merged cluster (subgroups with < 4 machines combined, so members can differ more than in other clusters): " + ", ".join("`%s` ×%d" % kv for kv in sub0.most_common()) + "."
        L.append(auto + " " + dtxt + (" " + DYN_TXT.get(dyn, "") if DYN_TXT.get(dyn) else "") + (" **Hypothesis:** " + h if h else "") + (" **%s**" % cl if cl else ""))
        L.append("")
        ex = members[:3] if not hyp.get(k, {}).get("examples") else [x for x in members if x[0] in hyp[k]["examples"]][:3] or members[:3]
        for m, f in ex:
            L.append("- `%s` (id %s; alpha %s; width %s; %s)" % (m, f["id"], f.get("alpha"), f.get("final_width"), f.get("side_pattern")))
            for d, t in (f.get("snapshots") or [])[-2:]:
                L.append("    - %s: `%s`" % (d, t[:400]))
            lsn = (f.get("long_snapshots") or {}).get("snapshots") or []
            if lsn:
                q = lsn[-1]
                L.append("    - t=%d≈2^%d (macro sim)%s: `%s`" % (q["t"], round(q["log2t"]), " [only the 400 runs nearest the head on each side]" if q["elided_runs"] else "", q["tape"][:400]))
        L.append("")
        L.append("<details><summary>all members</summary>\n")
        L.append(", ".join("`%s`" % f["id"] for m, f in members))
        L.append("\n</details>\n")
    open(adir + "/clusters.md", "w").write("\n".join(L))
    write_dynamics_md(adir, feats, cid, idx)
    print("clusters:", len(order))
    for k in order:
        print(cid[k], cnt[k], k)

if __name__ == "__main__":
    main()
