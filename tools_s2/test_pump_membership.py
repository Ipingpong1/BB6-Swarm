#!/usr/bin/env python3
"""
test_pump_membership.py -- tests the pumping argument behind ctl-lb-v1 against VALID ctl-macro-v1
certificates (k = 1).

For a valid certificate and a reachable configuration C (word extent as in sim_member / check_ctl:
the START word, grown by one block whenever the head leaves it) with a run p w^e s on one side of the
head, read the run with that side's DFA, find the first state repetition state(p w^i) =
state(p w^(i+d)) (i + d <= n), and, if e >= i + d, build C+t*d (t = 1, 2, 3) and C-d.  The argument
says these pumped configurations are in L (same DFA state after the run), hence never halt and every
configuration they reach at a macro boundary is in L as well.  This program checks exactly that by
simulation.  Any failure would mean the argument or check_ctl's semantics is wrong.

    python3 test_pump_membership.py CERTS.jsonl [T] [T2] [every]
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_ctl


def parse(machine):
    groups = machine.split("_")
    tr = {}
    for q, g in enumerate(groups):
        for b in (0, 1):
            t = g[3 * b:3 * b + 3]
            ok = "-" not in t
            tr[q, b] = (int(t[0]), 1 if t[1] == "R" else -1, ord(t[2]) - 65) if ok else None
    return tr


def member(cert, acc, tape, pos, q, lo, hi, side):
    left, right = cert["left"], cert["right"]
    s = 0
    for i in range(lo, pos):
        s = left[s][tape.get(i, 0)]
    r = 0
    for i in range(hi, pos, -1):
        r = right[r][tape.get(i, 0)]
    return (s, q, side, tape.get(pos, 0), r) in acc


def follow(cert, acc, tr, tape, pos, q, lo, hi, side, T2):
    """simulate T2 steps from an (assumed member) configuration, checking membership each step.
    Incremental: Ls[x] = left state after reading cells lo..x-1, Rs[x] = right state after reading
    cells hi..x+1 (only the head cell changes per step); full recompute when lo / hi grow."""
    left, right = cert["left"], cert["right"]
    tape = dict(tape)

    def rebuild():
        Ls, Rs = {lo: 0}, {hi: 0}
        s = 0
        for x in range(lo, hi + 1):
            s = left[s][tape.get(x, 0)]
            Ls[x + 1] = s
        r = 0
        for x in range(hi, lo - 1, -1):
            r = right[r][tape.get(x, 0)]
            Rs[x - 1] = r
        return Ls, Rs
    Ls, Rs = rebuild()
    if (Ls[pos], q, side, tape.get(pos, 0), Rs[pos]) not in acc:
        return "pumped configuration NOT in L"
    for t in range(T2):
        x = tr[q, tape.get(pos, 0)]
        if x is None:
            return "HALTS after %d steps" % t
        tape[pos] = x[0]
        side = 0 if x[1] == 1 else 1
        if x[1] == 1:
            Ls[pos + 1] = left[Ls[pos]][x[0]]
        else:
            Rs[pos - 1] = right[Rs[pos]][x[0]]
        pos += x[1]
        q = x[2]
        if pos < lo or pos > hi:
            lo, hi = min(lo, pos), max(hi, pos)
            Ls, Rs = rebuild()
        inL = (Ls[pos], q, side, tape.get(pos, 0), Rs[pos]) in acc
        if t % 101 == 0 and inL != member(cert, acc, tape, pos, q, lo, hi, side):
            raise AssertionError("incremental membership disagrees with direct computation")
        if not inL:
            return "successor at step %d NOT in L" % (t + 1)
    return None


def runs(tape, a, b, maxp=4, emin=2):
    """maximal-ish runs (start, p, e) inside [a, b) (greedy)."""
    out = []
    i = a
    while i < b:
        best = None
        for p in range(1, maxp + 1):
            e = 1
            while i + (e + 1) * p <= b and all(tape.get(i + e * p + j, 0) == tape.get(i + j, 0) for j in range(p)):
                e += 1
            if e >= emin and (best is None or e * p > best[1] * best[2]):
                best = (i, p, e)
        if best:
            out.append(best)
            i += best[1] * best[2]
        else:
            i += 1
    return out


def pump(tape, start, p, e, add, pos, lo, hi):
    """insert (add > 0) or remove (add < 0) |add| copies at the run's right end."""
    b = start + e * p
    sh = add * p
    t2 = {}
    for x, v in tape.items():
        if x < b + min(sh, 0):
            t2[x] = v
        elif x >= b:
            t2[x + sh] = v
    for c in range(max(sh, 0)):
        t2[b + c] = tape.get(start + c % p, 0)
    npos = pos + sh if pos >= b else pos
    nlo = lo if lo < b else lo + sh
    nhi = hi + sh if hi >= b else hi
    return t2, npos, nlo, nhi


def main():
    certs = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
    T = int(sys.argv[2]) if len(sys.argv) > 2 else 3000
    T2 = int(sys.argv[3]) if len(sys.argv) > 3 else 2000
    every = int(sys.argv[4]) if len(sys.argv) > 4 else 97
    ncert = tests = fails = 0
    for c in certs:
        if c.get("k") != 1:
            continue
        ok, why = check_ctl.check(c)
        if not ok:
            continue
        ncert += 1
        print("cert %d %s tests so far %d failures %d" % (ncert, c["machine"], tests, fails), flush=True)
        acc = set(tuple(x) for x in c["accept"])
        tr = parse(c["machine"])
        st = c.get("start", {"steps": 0, "side": "L"})
        tape, pos, q = {}, 0, 0
        for _ in range(st["steps"]):
            x = tr[q, tape.get(pos, 0)]
            tape[pos] = x[0]; pos += x[1]; q = x[2]
        ones = [x for x in tape if tape[x]]
        lo, hi = min(ones + [pos]), max(ones + [pos])
        side = 0 if st["side"] == "L" else 1
        for t in range(T):
            if t % every == 0:
                for (dside, dfa) in ((0, c["left"]), (1, c["right"])):
                    n = len(dfa)
                    seg = (lo, pos) if dside == 0 else (pos + 1, hi + 1)
                    for (rs, p, e) in runs(tape, *seg):
                        # states along the run, read from the outer end
                        if dside == 0:
                            s = 0
                            for i in range(lo, rs):
                                s = dfa[s][tape.get(i, 0)]
                            unit = [tape.get(rs + j, 0) for j in range(p)]
                        else:
                            s = 0
                            for i in range(hi, rs + e * p - 1, -1):
                                s = dfa[s][tape.get(i, 0)]
                            unit = [tape.get(rs + e * p - 1 - j, 0) for j in range(p)]
                        seen = {s: 0}
                        rep = None
                        for j in range(1, n + 1):
                            for bit in unit:
                                s = dfa[s][bit]
                            if s in seen:
                                rep = (seen[s], j - seen[s])
                                break
                            seen[s] = j
                        if rep is None:
                            continue
                        i0, d = rep
                        if e < i0 + d:
                            continue
                        for add in (d, 2 * d, 3 * d, -d):
                            if e + add < 0 or (add < 0 and e + add < i0):
                                continue
                            t2, npos, nlo, nhi = pump(tape, rs, p, e, add, pos, lo, hi)
                            tests += 1
                            res = follow(c, acc, tr, t2, npos, q, nlo, nhi, side, T2)
                            if res:
                                fails += 1
                                print("FAIL", c["machine"], "t", t, "side", dside, "run", rs - pos, p, e,
                                      "pump", add, res)
            x = tr[q, tape.get(pos, 0)]
            if x is None:
                print("BUG: certified machine halts", c["machine"])
                break
            tape[pos] = x[0]
            side = 0 if x[1] == 1 else 1
            pos += x[1]
            q = x[2]
            lo, hi = min(lo, pos), max(hi, pos)
    print("certificates %d, pumped configurations tested %d, failures %d" % (ncert, tests, fails))


if __name__ == "__main__":
    main()
