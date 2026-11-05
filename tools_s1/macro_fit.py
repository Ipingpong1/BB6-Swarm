#!/usr/bin/env python3
"""s1-triage: fit macro-step maps between successive macro configurations (from trace_analyze output).

For machines with a dominant transfer rule, macro configurations are exponent vectors at the start of each
maximal run of the rule. We fit, for each output coordinate j, y_j = a*x_d + b*x_j + c on each residue class
of the dominant coordinate x_d modulo q (q = denominator of the transfer ratio, or 2,3 tried), with small
rational coefficients, and report whether the fit is exact on all observed transitions.
Output: JSON lines {id, machine, q, dominant, fits:[...], exact_frac, drift:{...}}. Heuristic, not a proof.
"""
import json, sys, collections
from fractions import Fraction

def solve_exact(rows):
    """rows: list of (features tuple, y). Find rational coefficients via least squares then verify exactly."""
    n = len(rows[0][0])
    if len(rows) < n + 1:
        return None
    # Gaussian elimination on normal equations with Fractions
    A = [[Fraction(0)] * n for _ in range(n)]
    B = [Fraction(0)] * n
    for x, y in rows:
        for i in range(n):
            B[i] += x[i] * y
            for j in range(n):
                A[i][j] += x[i] * x[j]
    # solve
    M = [A[i] + [B[i]] for i in range(n)]
    for c in range(n):
        piv = next((r for r in range(c, n) if M[r][c] != 0), None)
        if piv is None:
            return None
        M[c], M[piv] = M[piv], M[c]
        for r in range(n):
            if r != c and M[r][c] != 0:
                fct = M[r][c] / M[c][c]
                M[r] = [a - fct * b for a, b in zip(M[r], M[c])]
    coef = [M[i][n] / M[i][i] for i in range(n)]
    coef = [c.limit_denominator(12) for c in coef]
    ok = sum(1 for x, y in rows if sum(c * xi for c, xi in zip(coef, x)) == y)
    return coef, ok

def fit_machine(r):
    mc = r.get("macro_configs") or []
    mc = [v for t, v in mc]
    out = {"id": r["id"], "machine": r["machine"], "n_macro": len(mc)}
    if len(mc) < 8:
        return out
    n = len(mc[0])
    pairs = [(a, b) for a, b in zip(mc, mc[1:]) if len(a) == n and len(b) == n]
    if len(pairs) < 6:
        return out
    # dominant coordinate = the one with largest final value
    d = max(range(n), key=lambda k: mc[-1][k])
    out["dominant"] = d
    tr = r.get("transfer") or {}
    qs = []
    try:
        q0 = Fraction(tr.get("ratio_exp", "1")).denominator
        if q0 > 1:
            qs.append(q0)
    except Exception:
        pass
    for q in (2, 3, 4, 6):
        if q not in qs:
            qs.append(q)
    best = None
    for q in [1] + qs:
        fits = []
        tot_ok = tot = 0
        for res in range(q):
            sub = [(a, b) for a, b in pairs if a[d] % q == res]
            if not sub:
                continue
            for j in range(n):
                rows = [((Fraction(a[d]), Fraction(a[j]) if j != d else Fraction(0), Fraction(1)), Fraction(b[j])) for a, b in sub]
                # drop the duplicate feature if j == d
                if j == d:
                    rows = [((x[0], x[2]), y) for x, y in rows]
                sol = solve_exact(rows) if len(rows) >= 3 else None
                # full affine alternative: x_j' = sum_i A_i x_i + c
                rows_full = [(tuple(Fraction(v) for v in a) + (Fraction(1),), Fraction(b[j])) for a, b in sub]
                sol_full = solve_exact(rows_full) if len(rows_full) >= n + 2 else None
                if sol_full and (sol is None or sol_full[1] > sol[1]):
                    coef, ok = sol_full
                    fits.append({"res": res, "j": j, "n": len(rows), "coef_full": [str(c) for c in coef], "coef": None, "ok": ok})
                    tot_ok += ok
                    tot += len(rows)
                    continue
                if sol is None:
                    fits.append({"res": res, "j": j, "n": len(rows), "coef": None, "ok": 0})
                    tot += len(rows)
                    continue
                coef, ok = sol
                fits.append({"res": res, "j": j, "n": len(rows), "coef": [str(c) for c in coef], "ok": ok})
                tot_ok += ok
                tot += len(rows)
        frac = tot_ok / max(tot, 1)
        if best is None or frac > best[1] + 1e-9:
            best = (q, frac, fits)
        if frac == 1.0:
            break
    q, frac, fits = best
    out["q"] = q
    out["exact_frac"] = round(frac, 3)
    # human-readable rule for dominant coordinate
    desc = []
    for f in fits:
        if f["j"] == d and f["coef"]:
            a, c = f["coef"]
            desc.append("x%d≡%d (mod %d): x%d' = %s*x%d + %s  [%d/%d exact]" % (d, f["res"], q, d, a, d, c, f["ok"], f["n"]))
    out["dominant_rule"] = desc
    others = []
    for f in fits:
        if f["j"] != d and f["coef"]:
            a, b, c = f["coef"]
            others.append("x%d≡%d: x%d' = %s*x%d + %s*x%d + %s [%d/%d]" % (d, f["res"], f["j"], a, d, b, f["j"], c, f["ok"], f["n"]))
    for f in fits:
        if f.get("coef_full"):
            terms = " + ".join("%s*x%d" % (c, i) for i, c in enumerate(f["coef_full"][:-1]) if c != "0")
            others.append("x%d≡%d: x%d' = %s + %s [%d/%d, full affine]" % (d, f["res"], f["j"], terms or "0", f["coef_full"][-1], f["ok"], f["n"]))
    out["other_rules"] = others
    # drift of non-dominant coordinates
    drift = {}
    for j in range(n):
        if j == d:
            continue
        ds = [b[j] - a[j] for a, b in pairs]
        neg = [x for x in ds if x < 0]
        pos = [x for x in ds if x > 0]
        drift[j] = {"mean": round(sum(ds) / len(ds), 3), "min": min(ds), "max": max(ds),
                    "first": mc[0][j], "last": mc[-1][j],
                    "frac_neg": round(len(neg) / len(ds), 3), "frac_pos": round(len(pos) / len(ds), 3),
                    "median_neg": sorted(neg)[len(neg) // 2] if neg else 0, "median_pos": sorted(pos)[len(pos) // 2] if pos else 0}
    out["drift"] = drift
    g = [b[d] / a[d] for a, b in pairs if a[d] > 0]
    g.sort()
    out["growth_median"] = round(g[len(g) // 2], 4) if g else None
    return out

def main():
    for fn in sys.argv[1:]:
        for line in open(fn):
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            print(json.dumps(fit_machine(r)))

if __name__ == "__main__":
    main()
