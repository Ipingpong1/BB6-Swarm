#!/usr/bin/env python3
"""
check_fool.py -- checker for "ctl-fool-v1" FOOLING-SET lower-bound certificates (standard library only).

Like ctl-lb-v1 (check_lb.py), a ctl-fool-v1 certificate does NOT decide a machine.  It proves that a
class of closed-tape-language certificates cannot exist for it:

    no set L of configurations that (1) contains every configuration reached from the blank tape at a
    step >= T0 = min(times) (true for every closed language containing the configuration at step T0,
    e.g. every certificate whose start is at or before T0), (2) contains no configuration that halts
    (true for every closed language without halting configurations), and (3) has the form
        L = { u . r : there is a state s in A(u) with (s, r) in R }
    where A is a finite automaton (DFA or NFA) with <= N states reading a word u that represents the
    part of the tape strictly LEFT of the head from its left end (side "L"; side "R": the part strictly
    RIGHT of the head, read from its right end), r is the rest of the configuration (head cell, other
    side, state, any extra bits of the certificate) and R is ANY relation.
(3) covers FAR / MITM-DFA style certificates and ctl-macro-v1 with k = 1 (left resp. right DFA).

Format:
  {"format": "ctl-fool-v1", "machine": M, "side": "L"|"R", "times": [t_0, ..., t_(n-1)], "N": n - 1,
   "witnesses": [[x, y, dir, s], ...]}
Witness [x, y, dir, s] (0 <= x < y < n): with C_i the configuration after t_i steps, dir 0 means the
CROSSING "side part of C_x + rest of C_y" halts after exactly s steps, dir 1 means "side part of C_y +
rest of C_x" does (step s+1 would use an undefined transition).  The crossing "side part of C_a + rest
of C_b" is the configuration whose head is at cell 0, whose state is C_b's state, whose cells on the
claimed side of the head (x < 0 for L, x > 0 for R) are C_a's cells at the same offset from C_a's head
and whose other cells (head cell included) are C_b's cells at the same offset from C_b's head.

Checked here: the machine runs max(times) steps from blank without halting; N + 1 <= n; every pair
x < y of indices has a witness; every witness crossing halts after exactly the claimed number of steps.

Argument: suppose A has <= N < n states.  Each C_i is in L by (1): fix a word u_i . r_i representing it
and a state s_i in A(u_i) with (s_i, r_i) in R.  Two of the n states coincide, s_x = s_y (x < y).  This
state lies in A(u_x) and in A(u_y), so u_x . r_y and u_y . r_x are in L by (3).  These words represent the two crossings of C_x and C_y (the part u of a word is any
representation of the side part, the rest r any representation of the rest; their concatenation
represents the crossed configuration).  The witness for the pair says one of them halts, contradicting
(2).  Nothing is assumed about the right-hand information R, so the bound holds for every right side.

    python3 check_fool.py CERT.json | --jsonl FILE
"""
import json
import sys


def parse_machine(text):
    rows = text.strip().split("_")
    delta = {}
    for q, row in enumerate(rows):
        for b in range(2):
            t = row[3 * b:3 * b + 3]
            if len(t) != 3:
                raise ValueError("bad machine")
            if t[0] == "-" or t[1] == "-" or t[2] == "-":
                delta[q, b] = None
            else:
                if t[0] not in "01" or t[1] not in "LR" or not ("A" <= t[2] <= chr(ord("A") + len(rows) - 1)):
                    raise ValueError("bad transition %r" % t)
                delta[q, b] = (int(t[0]), 1 if t[1] == "R" else -1, ord(t[2]) - 65)
    return delta


def halts_after_exactly(delta, tape, pos, q, s):
    """True iff the configuration executes exactly s steps and then has an undefined transition."""
    for _ in range(s):
        tr = delta[q, tape.get(pos, 0)]
        if tr is None:
            return False
        tape[pos] = tr[0]
        pos += tr[1]
        q = tr[2]
    return delta[q, tape.get(pos, 0)] is None


def check(c):
    if c.get("format") != "ctl-fool-v1":
        return False, "format"
    delta = parse_machine(c["machine"])
    side = c["side"]
    times = [int(t) for t in c["times"]]
    n, N = len(times), int(c["N"])
    if side not in ("L", "R") or n < 2 or N < 1 or N > n - 1 or any(t < 0 for t in times):
        return False, "bad fields"
    # configurations after t_i steps (relative to the head: dict offset -> symbol, state)
    want = sorted(set(times))
    confs = {}
    tape, pos, q, t = {}, 0, 0, 0
    for tt in want:
        while t < tt:
            tr = delta[q, tape.get(pos, 0)]
            if tr is None:
                return False, "machine halts at step %d, before step %d" % (t, tt)
            tape[pos] = tr[0]
            pos += tr[1]
            q = tr[2]
            t += 1
        confs[tt] = ({x - pos: v for x, v in tape.items() if v}, q)
    if delta[q, tape.get(pos, 0)] is None:
        return False, "configuration at step %d is halting" % t

    def crossing(a, b):   # side part of C_a + rest of C_b
        ta, _ = confs[times[a]]
        tb, qb = confs[times[b]]
        if side == "L":
            cells = {x: v for x, v in ta.items() if x < 0}
            cells.update({x: v for x, v in tb.items() if x >= 0})
        else:
            cells = {x: v for x, v in ta.items() if x > 0}
            cells.update({x: v for x, v in tb.items() if x <= 0})
        return cells, qb

    cover = set()
    for wit in c["witnesses"]:
        if len(wit) != 4:
            return False, "bad witness %r" % (wit,)
        x, y, d, s = int(wit[0]), int(wit[1]), int(wit[2]), int(wit[3])
        if not (0 <= x < y < n) or d not in (0, 1) or s < 0:
            return False, "bad witness %r" % (wit,)
        a, b = (x, y) if d == 0 else (y, x)
        cells, qb = crossing(a, b)
        if not halts_after_exactly(delta, cells, 0, qb, s):
            return False, "crossing (side part of %d, rest of %d) does not halt after exactly %d steps" % (a, b, s)
        cover.add((x, y))
    missing = [(x, y) for x in range(n) for y in range(x + 1, n) if (x, y) not in cover]
    if missing:
        return False, "no witness for pairs %r" % missing[:5]
    return True, ("VALID: no closed language containing the configuration at step %d with a %s automaton "
                  "of <= %d states (reading the %s part)" % (min(times), side, N,
                                                             "left" if side == "L" else "right"))


if __name__ == "__main__":
    if sys.argv[1] == "--jsonl":
        nv = ni = 0
        for line in open(sys.argv[2]):
            if not line.strip():
                continue
            c = json.loads(line)
            ok, why = check(c)
            nv += ok
            ni += not ok
            print(c["machine"], c["side"], c["N"], "VALID" if ok else "INVALID", why)
        print("valid %d invalid %d" % (nv, ni))
        sys.exit(0 if ni == 0 else 1)
    ok, why = check(json.load(open(sys.argv[1])))
    print("VALID" if ok else "INVALID", why)
    sys.exit(0 if ok else 1)
