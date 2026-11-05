#!/usr/bin/env python3
"""s1-triage: per-STAGE values of the big counter from macrosim phase events (MACROSIM_PHASE output).

A stage start is an event whose largest token has block B while the previous event's largest token had a
different block (B is given, e.g. '10' for 175628 at MACROSIM_K=2). For each stage start: step, x = exponent
of that token, x mod q, and the offset y - (p/q) x to the next recorded stage when exactly one p/q stage lies
between them (p/q = median ratio of consecutive stage values, limit_denominator(4)); 'skip' when stages were
not recorded (event caps / missed sweep ends). The remaining tokens are printed as the auxiliary structure.

Reading: a sustained non-integer ratio p/q on an integer counter forces the offset to depend on x mod q (or on
other tape data); the table shows which. This is an observation over a finite window, NOT a proof of anything.
Exactness: exponents are exact block counts of the macro simulation at block size k (the macro simulation is
checked against direct simulation with `macrosim check`); cells = k * exponent * len(block)/k.
Usage: python3 stage_map.py events.jsonl BLOCK [p/q]  > table.tsv
"""
import json, sys, statistics
from fractions import Fraction

def main():
    fn, B = sys.argv[1], sys.argv[2]
    d = json.loads(open(fn).readline())
    st = []
    prev = None
    for t, side, s, head, tok in d["events"]:
        toks = [(b, int(c)) for b, _, c in (x.partition("^") for x in tok.split())]
        if not toks:
            continue
        i = max(range(len(toks)), key=lambda j: toks[j][1])
        if toks[i][0] == B and prev != B:
            st.append((t, toks[i][1], " ".join("%s^%d" % bc for j, bc in enumerate(toks) if j != i)))
        prev = toks[i][0]
    if len(sys.argv) > 3:
        r = Fraction(sys.argv[3])
    else:
        rs = sorted(y / x for (_, x, _), (_, y, _) in zip(st, st[1:]) if x > 0)
        r = Fraction(statistics.median(rs)).limit_denominator(4) if rs else Fraction(1)
    q = r.denominator
    print("# %s %s block=%s k=%s steps=%s ratio=%s stages=%d" % (d["id"], d["machine"], B, d.get("k"), d.get("steps"), r, len(st)))
    print("step\tx\tx_mod_%d\tnext\toffset(next-%s*x)\trest" % (q, r))
    for n, (t, x, rest) in enumerate(st):
        if n + 1 < len(st):
            y = st[n + 1][1]
            off = y - r * x
            # one stage in between iff y is closer to r*x than to r^2*x
            one = abs(y - r * x) < abs(y - r * r * x)
            o = str(off) if one else "skip"
        else:
            y, o = "", ""
        print("%d\t%d\t%d\t%s\t%s\t%s" % (t, x, x % q, y, o, rest))

if __name__ == "__main__":
    main()
