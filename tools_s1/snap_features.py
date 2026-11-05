#!/usr/bin/env python3
"""s1-triage: long-time structure features from macrosim snapshots (tools_s1/macrosim.c, MACROSIM_SNAP).

Input: snapshot JSON lines (several per machine, at 2^30, 2^32, 2^34, 2^36). Each k-cell block run is reduced
to its primitive period (e.g. 111111111111^n -> 1^(12n)) and adjacent equal tokens are merged, giving a
cell-level run-length tape. Per machine we report:
  tokens            readable tape at every snapshot (elided in the middle if long)
  n_tokens          token count per snapshot (constant = fixed register structure; growing = lists/nesting)
  shape_stable      True if the coarse shape (sequence of base blocks of tokens with exponent >= 4, and the
                    head side) is identical in the last 3 snapshots
  exp_growth        for stable shapes: per big token, log4(exponent ratio) between consecutive snapshots
                    (time grows x4 between snapshots, so 0.5 = sqrt-like, 1 = linear, 0 = constant)
  total_ones        number of 1 cells (when nothing was elided)
Usage: python3 snap_features.py snap*.jsonl > analysis/snapshots.jsonl
Heuristic description only.
"""
import json, sys, math, collections, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import macro_compress, nest_tokens, toks_str  # noqa: E402

BIG = 4

def prim(b):
    n = len(b)
    for p in range(1, n + 1):
        if n % p == 0 and b == b[:p] * (n // p):
            return b[:p], n // p
    return b, 1

def to_tokens(runs):
    """k-block runs -> cell-level tokens: periodic runs become prim^m, single aperiodic blocks are split into
    cells, then everything is merged so that e.g. '1^20724 111101111111' becomes '1^20728 0 1^7'."""
    out = []
    def add(b, c):
        if out and out[-1][0] == b:
            out[-1][1] += c
        else:
            out.append([b, c])
    for b, c in runs:
        pb, m = prim(b)
        if len(pb) == 1 or c * m > 1 and len(pb) < len(b):
            add(pb, c * m)
        elif c == 1:
            for ch in b:
                add(ch, 1)
        else:
            add(b, c)
    return out

def merge(toks):
    out = []
    for b, c in toks:
        if out and out[-1][0] == b:
            out[-1][1] += c
        else:
            out.append([b, c])
    return out

SENT = 64   # tokens covering >= SENT cells are kept as-is; the cells in between are block-compressed

def pretty(toks):
    """cell-level tokens -> greedy block compression (blocks <= 12) of the stretches between long tokens."""
    out, buf = [], []
    def flush():
        if buf:
            out.extend(macro_compress("".join(buf)))
            buf.clear()
    for b, c in toks:
        if len(b) * c >= SENT:
            flush()
            out.append((b, c))
        else:
            buf.append(b * c)
    flush()
    m = []
    for b, c in out:
        if m and m[-1][0] == b:
            m[-1] = (b, m[-1][1] + c)
        else:
            m.append((b, c))
    return m

def tok_str(toks, maxn=60):
    s = [("(%s)^%d" % (b, c) if len(b) > 1 else "%s^%d" % (b, c)) if c > 1 else b for b, c in toks]
    if len(s) > maxn:
        s = s[: maxn // 2] + ["..(%d tokens).." % (len(s) - maxn)] + s[-maxn // 2:]
    return " ".join(s)

def rotcls(b):
    return min(b[i:] + b[:i] for i in range(len(b)))

def strip_zeros(toks):
    while toks and toks[0][0] == "0":
        toks = toks[1:]
    while toks and toks[-1][0] == "0":
        toks = toks[:-1]
    return toks

def main():
    by = collections.defaultdict(list)
    for fn in sys.argv[1:]:
        for line in open(fn):
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            by[d["machine"]].append(d)
    for mach, S in by.items():
        S.sort(key=lambda d: d["t"])
        snaps = []
        for d in S:
            L = to_tokens(d["left"])
            R = to_tokens(d["right"])
            elided = d["elided_left_runs"] + d["elided_right_runs"]
            full = merge(L + R)
            # head marker position (token index boundary): dir=1 -> head on first cell of R
            Ls = pretty(strip_zeros(merge(L)) if not d["elided_left_runs"] else merge(L))
            Rs = pretty(strip_zeros(merge(R)) if not d["elided_right_runs"] else merge(R))
            head = ("%s>" % d["state"]) if d["dir"] == 1 else ("<%s" % d["state"])
            P = pretty(strip_zeros(full))
            big = [(rotcls(b), c) for b, c in P if c >= BIG]
            ones = None if elided else sum(b.count("1") * c for b, c in full)
            snaps.append({"t": d["t"], "log2t": round(math.log2(d["t"]), 2), "elided_runs": elided,
                          "n_tokens": len(P), "n_big": len(big), "total_ones": ones,
                          "nested": toks_str(nest_tokens(P))[:400] if len(P) > 12 else None,
                          "head_side": "L" if sum(c * len(b) for b, c in Ls) < sum(c * len(b) for b, c in Rs) else "R",
                          "tape": (tok_str(Ls) + " " + head + " " + tok_str(Rs)).strip(),
                          "_shape": (tuple(b for b, c in big)), "_exps": [c for b, c in big]})
        res = {"id": S[0]["id"], "machine": mach, "k": S[0]["k"], "n_snapshots": len(snaps)}
        res["n_tokens"] = [s["n_tokens"] for s in snaps]
        res["total_ones"] = [s["total_ones"] for s in snaps]
        last3 = snaps[-3:]
        stable = len(last3) == 3 and all(s["_shape"] == last3[0]["_shape"] for s in last3) and all(s["elided_runs"] == 0 for s in last3)
        res["shape_stable"] = stable
        if stable and last3[0]["_shape"]:
            gr = []
            for a, b in zip(last3, last3[1:]):
                q = math.log(b["t"] / a["t"], 4)
                gr.append([round(math.log(max(y, 1) / max(x, 1), 4) / q, 3) for x, y in zip(a["_exps"], b["_exps"])])
            res["exp_growth"] = gr
            flat = [g for row in gr for g in row]
            res["exp_growth_max"] = max(flat)
            res["exp_growth_min"] = min(flat)
        # token-count growth per x4 time over the whole range
        nt = res["n_tokens"]
        res["any_elided"] = any(s["elided_runs"] for s in snaps)
        if len(nt) >= 2 and nt[0] > 0 and not res["any_elided"]:
            res["token_growth"] = round(math.log(max(nt[-1], 1) / max(nt[0], 1), 4) / math.log(snaps[-1]["t"] / snaps[0]["t"], 4), 3)
        res["snapshots"] = [{k: v for k, v in s.items() if not k.startswith("_")} for s in snaps]
        print(json.dumps(res))

if __name__ == "__main__":
    main()
