#!/usr/bin/env python3
"""s1-triage: ORDER in which the sweep-level steps are applied, for machines with several sweep rules.

Input: raw tools_s1/trace output (sweep-end events). Events are paired exactly as in trace_analyze.py
(next event within 6 with the same shape = side, state, token sequence with exponents >= 4 abstracted) and
each paired event gets a symbol = (side, transfer-ratio class of its exponent delta), ratios within 5%
merged; unpaired events / deltas without a ratio get no symbol. Consecutive repeats are collapsed (run-length encoding): a countdown that applies the same step n times is one
letter, so the measurement is about the CHOICE of the next rule, not about run lengths. On the collapsed word w:
  - period: smallest p <= 64 with w[i] == w[i+p] for >= 98% of i in the last two thirds (None if none),
  - factor complexity of w (distinct words of length L = 4, 6, 8, 12), compared with first-order Markov
    surrogates of w (same length, same letter-to-letter transition frequencies; mean of 3), and
  - run-length statistics of the uncollapsed sequence (median / max run).
Reading: periodic w -> the rule order is fixed (combined ratio fixed, clean); complexity well below the Markov
surrogate -> structured order (e.g. hierarchical / counter-like); complexity close to the surrogate -> the choice
of the next rule is as unpredictable as a Markov chain with these statistics: data-dependent, the Collatz-like
signature. CALIBRATION FAILED: the known Cryptids 166535 and 24009 look single-rule at the sweep level (their
data-dependent choice is far rarer than sweep ends), so this does NOT detect Collatz-like machines; kept for reference
only, not used in the report (notes/s1-triage.md, 12:45-13:00). Heuristic; finite window.
Usage: python3 rule_sequence.py trace*.jsonl > analysis/rule_sequence.jsonl
"""
import json, sys, collections, random
from fractions import Fraction

BIG = 4

def parse_tokens(s):
    toks = []
    for it in s.split(" "):
        if not it:
            continue
        b, _, c = it.partition("^")
        toks.append((b, int(c)))
    out = []
    for b, c in toks:
        if out and out[-1][0] == b:
            out[-1] = (b, out[-1][1] + c)
        else:
            out.append((b, c))
    return out

def ratio_of(dv):
    p = sum(x for x in dv if x > 0)
    n = -sum(x for x in dv if x < 0)
    if p == 0 and n == 0:
        return None
    return float("inf") if n == 0 else p / n

def factor_complexity(seq, L):
    return len({tuple(seq[i:i + L]) for i in range(len(seq) - L + 1)})

def period(seq, maxp=64):
    n = len(seq)
    lo = n // 3
    for p in range(1, maxp + 1):
        if n - lo - p < 3 * p:
            break
        ok = sum(1 for i in range(lo, n - p) if seq[i] == seq[i + p])
        if ok >= 0.98 * (n - lo - p):
            return p
    return None

def analyse(d):
    evs = d["events"]
    P = []
    for t, side, st, head, tok in evs:
        toks = parse_tokens(tok)
        sh = (side, st, tuple((b, c if c < BIG else None) for b, c in toks))
        P.append((t, sh, tuple(c for b, c in toks if c >= BIG)))
    reps = []          # ratio class representatives
    sym = []
    for i in range(len(P)):
        for j in range(i + 1, min(len(P), i + 7)):
            if P[j][1] == P[i][1]:
                dv = tuple(b - a for a, b in zip(P[i][2], P[j][2]))
                r = ratio_of(dv)
                if r is None:
                    break
                k = next((q for q, w in enumerate(reps) if w == r or (0 < r < float("inf") and 0 < w < float("inf") and abs(r - w) / max(r, w) <= 0.05)), None)
                if k is None:
                    reps.append(r)
                    k = len(reps) - 1
                sym.append((P[i][1][0], k))
                break
    res = {"id": d["id"], "machine": d["machine"], "n_events": len(P), "n_symbols": len(sym), "steps": d.get("steps")}
    if len(sym) < 100:
        res["label"] = "too-few-paired-steps"
        return res
    cnt = collections.Counter(sym)
    names = {}
    for (side, k), v in cnt.most_common():
        r = reps[k]
        rr = "inf" if r == float("inf") else str(Fraction(r).limit_denominator(12))
        names[(side, k)] = "%s:%s" % ("L" if side < 0 else "R", rr)
    seq = [names[s] for s in sym]
    res["symbols"] = {names[s]: v for s, v in cnt.most_common(8)}
    w, runs = [], []
    for x in seq:
        if w and w[-1] == x:
            runs[-1] += 1
        else:
            w.append(x)
            runs.append(1)
    rs = sorted(runs)
    res["n_runs"] = len(w)
    res["run_median"] = rs[len(rs) // 2]
    res["run_max"] = rs[-1]
    nsym = len([v for v in cnt.values() if v >= 0.05 * len(sym)])
    if nsym <= 1:
        res["label"] = "single-rule"
        return res
    if len(w) < 60:
        res["label"] = "few-rule-switches(%d)" % len(w)
        return res
    res["period"] = period(w)
    # first-order Markov surrogate of w (no self-transitions by construction)
    trans = collections.defaultdict(collections.Counter)
    for a, b in zip(w, w[1:]):
        trans[a][b] += 1
    Ls = [L for L in (4, 6, 8, 12) if L < len(w) // 4]
    res["factor_complexity"] = {L: factor_complexity(w, L) for L in Ls}
    sur = {L: 0.0 for L in Ls}
    for seed in range(3):
        rnd = random.Random(seed)
        x = w[0]
        u = [x]
        for _ in range(len(w) - 1):
            nx = trans.get(x)
            if not nx:
                x = w[rnd.randrange(len(w))]
            else:
                ks, vs = zip(*nx.items())
                x = rnd.choices(ks, vs)[0]
            u.append(x)
        for L in Ls:
            sur[L] += factor_complexity(u, L) / 3
    res["factor_complexity_markov"] = {L: round(v, 1) for L, v in sur.items()}
    Lr = 8 if 8 in Ls else Ls[-1]
    ratio = res["factor_complexity"][Lr] / max(sur[Lr], 1)
    res["complexity_ratio"] = round(ratio, 3)
    res["complexity_L"] = Lr
    if res["period"]:
        res["label"] = "periodic(p=%d)" % res["period"]
    elif ratio <= 0.4:
        res["label"] = "structured"
    elif ratio >= 0.75:
        res["label"] = "data-dependent"
    else:
        res["label"] = "intermediate"
    return res

def main():
    for fn in sys.argv[1:]:
        for line in open(fn):
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            print(json.dumps(analyse(d)))

if __name__ == "__main__":
    main()
