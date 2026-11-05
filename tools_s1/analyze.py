#!/usr/bin/env python3
"""s1-triage: turn simulator feature dumps (sim.c JSON lines) into behaviour features + clusters.

Usage: python3 analyze.py <out_dir> <jsonl files...>
Writes <out_dir>/clusters.json and <out_dir>/features_table.tsv (clusters.md is written by report.py).
Heuristic triage only -- nothing here is a proof of anything.
"""
import json, math, re, sys, collections

KNOWN_CRYPTIDS = {
    # Sources: sligocki/busy-beaver (github, cloned 2026-11-05) rust/src/validator.rs test names/comments,
    # Machines/6x2-Antihydra, Code/Tape_Pattern_Sim.py. Matching is done after canonicalisation (canon()).
    "1RB1RA_0LC1LE_1LD1LC_1LA0LB_1LF1RE_---0RA": "KNOWN CRYPTID: Antihydra (Collatz-like; sligocki validator test_antihydra; nickdrozd CRYPTIDS set)",
    "1RB1RA_0RC1RC_1LD0LF_0LE1LE_1RA0LB_---0LC": "KNOWN CRYPTID: mxdys 'probviously halting' BB(6) Cryptid (sligocki validator test_62_mxdys_halt_cryptid1; C(a,b,c) = $ 1^2a+1 C> 0^2b 1^c 01 $)",
    "1RB0RD_0RC1RE_1RD0LA_1LE1LC_1RF0LD_---0RA": "KNOWN CRYPTID: Lucy's Moonlight (nickdrozd/busy-beaver-stuff test/prog_data.py CRYPTIDS set: MOONLIGHT); also sligocki validator test_62_racheline_halt_cryptid ('probviously halting'; C(a,b,c) = 0^inf 1011^a 1^b 10^c C> 0^inf)",
    "1RB---_0RC0RD_1LD1RB_0LE0LC_1RA0LF_1LD1LE": "STUDIED: example machine in sligocki Code/Tape_Pattern_Sim.py with pattern '0^inf 1^a 10^b C> 1^c 0^inf' (cryptid status unknown here)",
}

# ---------------------------------------------------------------- machine normalisation
def parse(m):
    T = {}
    for s, grp in enumerate(m.split("_")):
        for r in range(2):
            x = grp[3 * r:3 * r + 3]
            T[(s, r)] = None if x[0] == "-" or x[2] in "ZH" else (int(x[0]), x[1], ord(x[2]) - 65)
    return T

def fmt(T, n=6):
    out = []
    for s in range(n):
        g = ""
        for r in range(2):
            t = T.get((s, r))
            g += "---" if t is None else "%d%s%s" % (t[0], t[1], chr(65 + t[2]))
        out.append(g)
    return "_".join(out)

def tnf(m, mirror=False):
    """Rename states in order of first use during simulation (tree-normal-form style), optional L/R mirror.
    Unreached states keep a deterministic order afterwards. Used only for duplicate / cryptid matching."""
    T = parse(m)
    if mirror:
        T = {k: (None if v is None else (v[0], "L" if v[1] == "R" else "R", v[2])) for k, v in T.items()}
    order = [0]
    # BFS over transition table from A reading symbols 0 then 1 (order of discovery by table walk)
    tape = collections.defaultdict(int)
    pos, st = 0, 0
    for _ in range(5000):
        t = T[(st, tape[pos])]
        if t is None:
            break
        tape[pos] = t[0]
        pos += 1 if t[1] == "R" else -1
        st = t[2]
        if st not in order:
            order.append(st)
    for s in range(6):
        if s not in order:
            order.append(s)
    ren = {old: new for new, old in enumerate(order)}
    T2 = {}
    for (s, r), v in T.items():
        T2[(ren[s], r)] = None if v is None else (v[0], v[1], ren[v[2]])
    return fmt(T2)

def canon(m):
    a, b = tnf(m), tnf(m, True)
    # first move should be R by convention
    return a if a.split("_")[0][1] == "R" else b

# ---------------------------------------------------------------- tape compression
_PAT = {}
def _pat(blk):
    p = _PAT.get(blk)
    if p is None:
        p = _PAT[blk] = re.compile("(?:" + re.escape(blk) + ")+")
    return p

def runs_to_str(first, runs, cap=3000000):
    if -1 in runs or sum(runs) > cap:
        return None
    s, c = [], first
    for r in runs:
        s.append(str(c) * r)
        c ^= 1
    return "".join(s)

def macro_compress(s, maxk=12):
    """Greedy block compression: at each position choose block length k maximizing covered length.
    Returns list of tokens (block, count)."""
    toks = []
    i, n = 0, len(s)
    while i < n:
        best_cov, best_k, best_c = 1, 1, 1
        for k in range(1, maxk + 1):
            if i + 2 * k > n:
                break
            blk = s[i:i + k]
            m = _pat(blk).match(s, i)
            c = (m.end() - i) // k
            cov = c * k
            if c >= 2 and cov > best_cov:
                best_cov, best_k, best_c = cov, k, c
        if best_c >= 3 or (best_k == 1 and best_c >= 2):
            toks.append((s[i:i + best_k], best_c))
            i += best_k * best_c
        else:
            # literal char, merge with previous literal
            if toks and toks[-1][1] == 1:
                toks[-1] = (toks[-1][0] + s[i], 1)
            else:
                toks.append((s[i], 1))
            i += 1
    return toks

def nest_tokens(toks, maxlen=6, minrep=3):
    """Second-level compression: repeated identical token sequences -> ('[...]', count, inner)."""
    out = []
    i, n = 0, len(toks)
    while i < n:
        best = (1, 1)
        for L in range(2, maxlen + 1):
            if i + L * minrep > n:
                break
            seq = toks[i:i + L]
            c = 1
            while toks[i + c * L:i + (c + 1) * L] == seq:
                c += 1
            if c >= minrep and c * L > best[0] * best[1]:
                best = (L, c)
        L, c = best
        if c >= minrep:
            out.append(("[" + toks_str(toks[i:i + L]) + "]", c))
            i += L * c
        else:
            out.append(toks[i])
            i += 1
    return out

def toks_str(toks, head=None):
    parts = []
    for b, c in toks:
        if c == 1:
            parts.append(b)
        elif len(b) == 1:
            parts.append("%s^%d" % (b, c))
        else:
            parts.append("(%s)^%d" % (b, c))
    return " ".join(parts)

def toks_shape(toks, big=4):
    parts = []
    for b, c in toks:
        if c == 1:
            parts.append(b)
        elif c < big:
            parts.append("(%s)^%d" % (b, c) if len(b) > 1 else "%s^%d" % (b, c))
        else:
            parts.append(("(%s)" % b if len(b) > 1 else b) + "^n")
    return " ".join(parts)

def runs_compress(first, runs):
    """For huge tapes: compress at run level; runs list may contain -1 elision marker."""
    out = []
    c = first
    for r in runs:
        if r == -1:
            out.append("...")
            continue
        out.append("%d^%d" % (c, r) if r > 1 else str(c))
        c ^= 1
    return " ".join(out)

# ---------------------------------------------------------------- features
def lin_fit(xs, ys):
    n = len(xs)
    if n < 2:
        return 0.0, 0.0, 0.0
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    syy = sum((y - my) ** 2 for y in ys)
    if sxx == 0:
        return 0.0, my, 0.0
    a = sxy / sxx
    r2 = (sxy * sxy / (sxx * syy)) if syy > 0 else 1.0
    return a, my - a * mx, r2

def growth_features(d):
    cps = d["checkpoints"]  # [t, width, lmost, rmost, ones, reversals, sweeps, nrec]
    cps = [c for c in cps if c[0] >= 1 << 12]
    f = {}
    if len(cps) < 3:
        f["growth"] = "short"
        return f
    lt = [math.log2(c[0]) for c in cps]
    lw = [math.log2(max(c[1], 1)) for c in cps]
    tail = max(4, len(cps) // 2)
    a, b, r2 = lin_fit(lt[-tail:], lw[-tail:])
    f["alpha"] = round(a, 3)
    f["alpha_r2"] = round(r2, 3)
    # local exponents for last few doublings
    f["local_exp"] = [round(lw[i + 1] - lw[i], 3) for i in range(len(lw) - 6, len(lw) - 1) if i >= 0]
    # width increment per doubling (for log growth)
    ws = [c[1] for c in cps]
    f["dw_per_doubling"] = [ws[i + 1] - ws[i] for i in range(len(ws) - 6, len(ws) - 1) if i >= 0]
    # fit width ~ c*log2(t)
    al, bl, r2l = lin_fit(lt[-tail:], [float(w) for w in ws[-tail:]])
    f["log_slope"] = round(al, 3)
    f["log_r2"] = round(r2l, 3)
    # one-sidedness of growth
    L = -cps[-1][2]
    R = cps[-1][3]
    f["left_ext"], f["right_ext"] = L, R
    tot = L + R + 1
    f["right_frac"] = round(R / tot, 3)
    # left/right separate exponents
    def sexp(idx, sign):
        xs, ys = [], []
        for c in cps[-tail:]:
            v = sign * c[idx]
            if v > 0:
                xs.append(math.log2(c[0]))
                ys.append(math.log2(v))
        if len(xs) >= 3:
            return round(lin_fit(xs, ys)[0], 3)
        return None
    f["alpha_left"] = sexp(2, -1)
    f["alpha_right"] = sexp(3, 1)
    # density
    f["density"] = round(cps[-1][4] / max(cps[-1][1], 1), 3)
    # sweeps & reversals
    t_end = cps[-1][0]
    f["reversal_rate"] = round(cps[-1][5] / t_end, 4)
    sw = [c[6] for c in cps]
    f["sweeps"] = sw[-1]
    xs, ys = [], []
    for c in cps[-tail:]:
        if c[6] > 0:
            xs.append(math.log2(c[0]))
            ys.append(math.log2(c[6]))
    f["sweep_exp"] = round(lin_fit(xs, ys)[0], 3) if len(xs) >= 3 else None
    f["sweeps_per_rec"] = round(sw[-1] / max(cps[-1][7], 1), 4)

    # classify growth
    a = f["alpha"]
    le = f["local_exp"]
    last_dw = f["dw_per_doubling"]
    if d.get("overflow"):
        g = "linear"
    elif cps[-1][1] == cps[-4][1]:
        g = "bounded?"
    elif a > 0.85:
        g = "linear"
    elif 0.42 <= a <= 0.58 and r2 > 0.98:
        g = "sqrt"
    elif a < 0.2:
        # log growth = roughly constant width increment per doubling of t
        pos = [x for x in last_dw if x > 0]
        if len(pos) >= 4:
            med = sorted(pos)[len(pos) // 2]
            g = "log" if (max(pos) - min(pos) <= max(2, 0.6 * med) and len(pos) == len(last_dw)) else "log-bursty"
        else:
            g = "sublog/irregular"
    elif 0.58 < a <= 0.85:
        g = "power(%.2f)" % a
    else:
        g = "power(%.2f)" % a
    f["growth"] = g
    return f

def record_features(d):
    f = {}
    rec = d["rec"]
    nrec = d["nrec"]
    f["nrec"] = nrec
    f["nleft"], f["nright"] = d["nleft"], d["nright"]
    sr = d["side_runs_head"]
    srt = d["side_runs_tail"]
    f["nsideruns"] = d["nsideruns"]
    # side pattern classification
    if d["nleft"] < 0.02 * nrec or d["nright"] < 0.02 * nrec:
        sp = "one-sided-" + ("R" if d["nright"] > d["nleft"] else "L")
    else:
        mean_run = nrec / max(d["nsideruns"], 1)
        if mean_run <= 1.5:
            sp = "alternating"
        elif mean_run <= 8:
            sp = "alternating-burst"
        else:
            sp = "bursty"
    f["side_pattern"] = sp
    f["side_runs_tail"] = srt[-24:]
    # record gap growth: ratios of time at records n and 2n
    # use log-spaced rec entries; estimate t(n) ~ n^beta
    pts = [(r[0], r[1]) for r in rec if r[0] >= 16]
    if len(pts) >= 5:
        tail = pts[len(pts) // 2:]
        beta, _, r2 = lin_fit([math.log(p[0]) for p in tail], [math.log(p[1]) for p in tail])
        f["rec_beta"] = round(beta, 3)
        f["rec_beta_r2"] = round(r2, 4)
    # irregularity of burst sizes on the dominant side (Collatz-ish signature)
    runs = srt if len(srt) >= 8 else sr
    if len(runs) >= 8:
        # split by side parity: tail list parity unknown w.r.t. side, but alternate
        ev, od = runs[0::2], runs[1::2]
        big = ev if sum(ev) >= sum(od) else od
        big = [x for x in big if x > 0]
        if len(big) >= 4:
            lr = [math.log(big[i + 1] / big[i]) for i in range(len(big) - 1)]
            m = sum(lr) / len(lr)
            v = sum((x - m) ** 2 for x in lr) / len(lr)
            f["burst_logratio_mean"] = round(m, 3)
            f["burst_logratio_sd"] = round(math.sqrt(v), 3)
            # are bursts strictly increasing?
            f["burst_monotone"] = all(big[i + 1] >= big[i] for i in range(len(big) - 1))
            f["burst_last"] = big[-6:]
    return f

def snap_desc(s):
    return "%s t=%d st=%s head=%d w=%d" % (s["kind"], s["t"], "ABCDEF"[s["st"]], s["head"], s["width"])

def compress_snap(s, maxlen=700):
    st = runs_to_str(s["first"], s["runs"])
    if st is None:
        txt = runs_compress(s["first"], s["runs"][:80]) + (" ..." if len(s["runs"]) > 80 else "")
        return None, None, txt
    toks = macro_compress(st)
    txt = toks_str(nest_tokens(toks))
    if len(txt) > maxlen:
        txt = txt[:maxlen // 2] + " ... " + txt[-maxlen // 2 + 50:]
    return st, toks, txt

def unary_list(d):
    """Fraction of the final tape made of '1^a 0' entries (a >= 2, single 0 separators); entry stats and the
    largest modulus m such that all entries are congruent mod m."""
    s = d["snaps"][-1]
    runs = s["runs"]
    if not runs or -1 in runs:
        return {}
    c = s["first"]
    cells = sum(runs)
    vals = []
    covered = 0
    for i, r in enumerate(runs):
        sym = c ^ (i & 1)
        if sym == 1 and r >= 2 and i + 1 < len(runs) and runs[i + 1] == 1:
            vals.append(r)
            covered += r + 1
    f = {}
    if cells and vals:
        frac = covered / cells
        g = 0
        for v in vals:
            g = math.gcd(g, v - vals[0])
        cnt = collections.Counter(vals)
        top = cnt.most_common(1)[0][1] / len(vals)
        f["unary_list"] = {"frac": round(frac, 3), "n": len(vals), "distinct": len(cnt), "top_value_frac": round(top, 3),
                           "genuine": frac >= 0.4 and len(vals) >= 10 and len(cnt) >= 4 and top < 0.7,
                           "median": sorted(vals)[len(vals) // 2],
                           "max": max(vals), "common_modulus": g, "residue": (vals[0] % g) if g else None,
                           "sample": vals[:20]}
    return f

def burst_timing(d):
    """Group record bursts (start times within 2% of each other) and measure ratios of successive group start
    times; exact doubling (~2.0) indicates a clean exponential counter."""
    b = (d.get("bursts_head") or []) + (d.get("bursts_tail") or [])
    seen, bb = set(), []
    for side, sz, t0 in sorted(b, key=lambda z: z[2]):
        if t0 not in seen:
            seen.add(t0)
            bb.append((side, sz, t0))
    groups = []
    for side, sz, t0 in bb:
        if groups and t0 - groups[-1][1] < 0.02 * t0:
            groups[-1][1] = t0
            groups[-1][2] += sz
        else:
            groups.append([t0, t0, sz])
    gs = [g for g in groups if g[0] >= 2 ** 20]
    rat = [gs[i + 1][0] / gs[i][0] for i in range(len(gs) - 1)]
    f = {}
    if len(rat) >= 4:
        r = sorted(rat[-8:])
        f["burst_time_ratio"] = {"median": round(r[len(r) // 2], 3), "min": round(r[0], 3), "max": round(r[-1], 3),
                                 "n": len(rat), "last_sizes": [g[2] for g in gs[-6:]]}
    return f

def tape_features(d):
    f = {}
    snaps = d["snaps"]
    full = [s for s in snaps if s["runs"] or s["width"] <= 1]
    recs = [s for s in full if s["kind"].startswith("rec")]
    cps = [s for s in snaps if s["kind"] == "cp"]
    final = snaps[-1]
    f["final_nruns"] = final["nruns"]
    import hashlib
    f["final_hash"] = hashlib.sha1(json.dumps([final["first"], final["runs"], final["head"]]).encode()).hexdigest()[:16]
    f["final_width"] = final["width"]
    nr = [(s["t"], s["nruns"], s["width"]) for s in cps]
    if len(nr) >= 4:
        xs = [math.log2(x[0]) for x in nr[-8:]]
        ys = [math.log2(max(x[1], 1)) for x in nr[-8:]]
        f["runs_exp"] = round(lin_fit(xs, ys)[0], 3)
        f["runs_over_width"] = round(nr[-1][1] / max(nr[-1][2], 1), 4)
    snapl = []
    shapes = {}
    for kind in ("recL", "recR"):
        ks = [s for s in recs if s["kind"] == kind][-3:]
        shl = []
        for s in ks:
            st, toks, txt = compress_snap(s)
            if s is ks[-1]:
                snapl.append([snap_desc(s), txt])
            if toks is not None:
                shl.append(toks_shape(toks))
        shapes[kind] = shl
    st, toks, txt = compress_snap(final)
    snapl.append([snap_desc(final), txt])
    f["snapshots"] = snapl
    f["shape_stable"] = {k: (len(v) >= 2 and len(set(v)) == 1) for k, v in shapes.items() if v}
    if toks is not None:
        f["shape_final"] = toks_shape(toks)
        tot = len(st)
        cov = collections.Counter()
        for b, c in toks:
            if c >= 4:
                cov[b] += len(b) * c
        f["blocks"] = [[b, round(v / tot, 3)] for b, v in cov.most_common(4)]
        f["block_coverage"] = round(sum(cov.values()) / max(tot, 1), 3)
        f["n_big_tokens"] = sum(1 for b, c in toks if c >= 4)
        f["n_tokens_final"] = len(toks)
        lit = sum(len(b) * c for b, c in toks if c < 4)
        f["literal_frac"] = round(lit / max(tot, 1), 3)
        # exponents of big tokens (for counter/bouncer reasoning)
        f["big_exps"] = [c for b, c in toks if c >= 4][:40]
        # rotation classes of big blocks: e.g. 100/010/001 are phases of the same cyclic word
        rc = collections.defaultdict(lambda: [set(), 0])
        for b, c in toks:
            if c >= 4 and not b.startswith("["):
                canon_b = min(b[i:] + b[:i] for i in range(len(b)))
                rc[canon_b][0].add(b)
                rc[canon_b][1] += len(b) * c
        cls = sorted(rc.items(), key=lambda kv: -kv[1][1])
        f["block_classes"] = [[k, len(v[0]), round(v[1] / max(tot, 1), 3)] for k, v in cls[:4]]
        f["dominant_block_class"] = cls[0][0] if cls else None
        f["max_phases"] = max((len(v[0]) for k, v in cls), default=0)
        # nested (2nd-level) repetition counts and power-of-two-likeness of all counts >= 7
        nt = nest_tokens(toks)
        f["n_nested_groups"] = sum(1 for b, c in nt if b.startswith("["))
        counts = [c for b, c in toks if c >= 15] + [c for b, c in nt if b.startswith("[") and c >= 15]
        def near_pow2(c):
            k = round(math.log2(c))
            return min(abs(c - 2 ** k), abs(c - 2 ** k + 1), abs(c - 2 ** k - 1)) == 0
        f["pow2_frac"] = round(sum(1 for c in counts if near_pow2(c)) / len(counts), 3) if len(counts) >= 3 else None
    return f

def growth_bin(f):
    a = f.get("alpha")
    g = f.get("growth", "?")
    if a is None:
        return "SHORT"
    if g == "linear" or a > 0.8:
        return "LIN"
    if g == "bounded?":
        return "BOUNDED?"
    if a > 0.6:
        return "P0.7"
    if a >= 0.42:
        return "SQRT"
    if a >= 0.28:
        return "CBRT"
    if a >= 0.15:
        return "SLOWPOW"
    if g == "log":
        return "LOG"
    if g == "log-bursty":
        return "LOGB"
    return "SUBLOG"

def classify(f):
    blocks = f.get("blocks") or []
    lit = f.get("literal_frac")
    nbig = f.get("n_big_tokens")
    cov = f.get("block_coverage", 0)
    if lit is None:
        struct = "huge"
    elif lit > 0.25:
        struct = "irregular"
    elif nbig is not None and nbig <= 4:
        struct = "few-blocks"
    elif nbig is not None and nbig <= 12:
        struct = "multi-block"
    else:
        struct = "many-blocks"
    f["struct"] = struct
    rf = f.get("right_frac", 0.5)
    side = "1side" if (rf >= 0.97 or rf <= 0.03) else ("skew" if (rf >= 0.85 or rf <= 0.15) else "2side")
    f["side"] = side
    f["gbin"] = growth_bin(f)
    return "%s|%s|%s" % (f["gbin"], side, struct)

KNOWN_CANON = {}

def main():
    for k, v in KNOWN_CRYPTIDS.items():
        KNOWN_CANON[canon(k)] = v
    out_dir = sys.argv[1]
    rows = []
    for fn in sys.argv[2:]:
        for line in open(fn):
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    print("skip incomplete line in", fn, file=sys.stderr)
    feats = {}
    for d in rows:
        f = {"id": d["id"], "steps": d["steps"], "halted": d["halted"], "overflow": d["overflow"]}
        f.update(growth_features(d))
        f.update(record_features(d))
        f.update(tape_features(d))
        f.update(burst_timing(d))
        f.update(unary_list(d))
        f["unused_transitions"] = ["%s%d" % ("ABCDEF"[i // 2], i % 2) for i, u in enumerate(d["use"]) if u == 0]
        f["use_frac"] = [round(u / max(d["steps"], 1), 4) for u in d["use"]]
        f["canon"] = canon(d["machine"])
        f["cryptid_flag"] = KNOWN_CRYPTIDS.get(d["machine"]) or KNOWN_CANON.get(f["canon"])
        f["key"] = classify(f)
        feats[d["machine"]] = f
    json.dump(feats, open(out_dir + "/features_raw.json", "w"), indent=0)
    print("machines:", len(feats))
    c = collections.Counter(f["key"] for f in feats.values())
    for k, v in c.most_common():
        print(v, k)

if __name__ == "__main__":
    main()
