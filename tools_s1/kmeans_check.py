#!/usr/bin/env python3
"""s1-triage: unsupervised cross-check of the rule-based families.
Standardised numeric feature vectors -> k-means (numpy, several restarts) -> contingency table vs families
and adjusted Rand index. Usage: python3 kmeans_check.py analysis/clusters.json [k] > analysis/kmeans_check.md
"""
import json, sys, math, collections
import numpy as np

def vec(x):
    f = x["features"]
    dy = f.get("dynamics") or {}
    tr = dy.get("transfer") or {}
    try:
        from fractions import Fraction
        ratio = float(Fraction(tr.get("ratio_exp"))) if tr.get("ratio_exp") else 0.0
    except Exception:
        ratio = 0.0
    rf = (f.get("right_ext") or 0) / max((f.get("right_ext") or 0) + (f.get("left_ext") or 0) + 1, 1)
    side = abs(rf - 0.5) * 2
    v = [
        f.get("alpha") or 0.0,
        side,
        f.get("density") or 0.0,
        f.get("reversal_rate") or 0.0,
        math.log10(max(f.get("final_nruns") or 1, 1)) - math.log10(max(f.get("width") or 1, 1)),
        f.get("literal_frac") if f.get("literal_frac") is not None else 0.5,
        f.get("block_coverage") or 0.0,
        math.log1p(len(f.get("big_exponents") or [])),
        math.log1p(f.get("n_exp_classes") or 0),
        f.get("sweep_exp") or 0.0,
        f.get("pow2_frac") or 0.0,
        math.log1p(ratio),
        1.0 if dy.get("dyn") == "collatz-like" else 0.0,
        1.0 if dy.get("dyn") in ("multiplicative", "divisive") else 0.0,
        1.0 if dy.get("dyn") in ("conservative", "additive") else 0.0,
    ]
    return v

def kmeans(X, k, iters=100, restarts=20, seed=0):
    rng = np.random.default_rng(seed)
    best = None
    for r in range(restarts):
        C = X[rng.choice(len(X), k, replace=False)]
        for _ in range(iters):
            d = ((X[:, None, :] - C[None, :, :]) ** 2).sum(-1)
            lab = d.argmin(1)
            newC = np.array([X[lab == j].mean(0) if (lab == j).any() else C[j] for j in range(k)])
            if np.allclose(newC, C):
                break
            C = newC
        inertia = ((X - C[lab]) ** 2).sum()
        if best is None or inertia < best[0]:
            best = (inertia, lab)
    return best[1]

def ari(a, b):
    ct = collections.Counter(zip(a, b))
    na, nb = collections.Counter(a), collections.Counter(b)
    c2 = lambda n: n * (n - 1) / 2
    s = sum(c2(v) for v in ct.values())
    sa = sum(c2(v) for v in na.values())
    sb = sum(c2(v) for v in nb.values())
    n = c2(len(a))
    exp = sa * sb / n
    mx = (sa + sb) / 2
    return (s - exp) / (mx - exp) if mx != exp else 1.0

def main():
    d = json.load(open(sys.argv[1]))["machines"]
    k = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    ms = sorted(d)
    structural = len(sys.argv) > 3 and sys.argv[3] == "structural"
    X = np.array([vec(d[m])[:11] if structural else vec(d[m]) for m in ms], dtype=float)
    X = (X - X.mean(0)) / (X.std(0) + 1e-9)
    lab = kmeans(X, k)
    fam = [d[m]["family"] for m in ms]
    print("# k-means cross-check of the behaviour families (s1-triage)\n")
    if structural:
        print("**Structural features only** (first 11; no dynamics labels / transfer ratio, so this is not circular w.r.t. the family rules).\n")
    feats_txt = ("growth exponent, one-sidedness, density, reversal rate, runs/width, literal fraction, block coverage, "
                 "#big exponents, #exponent classes, sweep exponent, power-of-two fraction" + ("" if structural else ", transfer ratio, dynamics one-hots"))
    print("k-means (k=%d, 20 restarts) on standardised features (%s). Adjusted Rand index vs. families: **%.3f** "
          "(1 = identical partitions, 0 = chance).\n" % (k, feats_txt, ari(list(lab), fam)))
    fams = sorted(set(fam))
    print("| k-means cluster | size | " + " | ".join(f.split("-")[0] for f in fams) + " | example ids |")
    print("|---|---|" + "---|" * len(fams) + "---|")
    for j in range(k):
        idx = [i for i in range(len(ms)) if lab[i] == j]
        c = collections.Counter(fam[i] for i in idx)
        print("| K%d | %d | %s | %s |" % (j, len(idx), " | ".join(str(c.get(f, 0)) for f in fams),
                                          " ".join(d[ms[i]]["id"] for i in idx[:6])))
    print("\nFamilies that are split across many k-means clusters are behaviourally heterogeneous in these features; "
          "k-means clusters that mix families point at machines whose rule-based family may be debatable.")

if __name__ == "__main__":
    main()
