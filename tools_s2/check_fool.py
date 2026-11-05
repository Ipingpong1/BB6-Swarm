#!/usr/bin/env python3
"""
check_fool.py -- checker for "ctl-fool-v1" FOOLING-SET lower-bound certificates (standard library only).

Like ctl-lb-v1 (check_lb.py), a ctl-fool-v1 certificate does NOT decide a machine.  It proves that a
class of closed-tape-language certificates cannot exist for it:

    no set L of WORDS (finite representations u . r of configurations: u a word for the part of the
    tape strictly LEFT of the head, possibly with extra 0 cells at its far end, r one for the rest:
    head cell, state, the other side, any extra bits of the certificate) such that
    (1) every configuration reached from the blank tape at a step >= T0 = min(times) has a
        representation in L (true for every closed language containing the configuration at step T0,
        e.g. every certificate whose start is at or before T0),
    (2) no word of L represents a configuration that halts (true for every closed language without
        halting configurations, for word-level closure; for FAR / MITM-DFA with the usual leading /
        trailing 0 conventions word-level and configuration-level closure coincide; for ctl-macro-v1
        check_ctl verifies closure for every accepted word, growth by 0 blocks included), and
    (3) L = { u . r : there is a state s in A(u) with (s, r) in R } where A is a finite automaton (DFA
        or NFA) with <= N states reading u from its left end and R is ANY relation.
Side "R": the same with u the part strictly RIGHT of the head, read from its right end.  (3) covers
ctl-macro-v1 with k = 1 and MITM-DFA style certificates (left resp. right DFA; the scanned cell is part
of the rest r), and an NFA reading the whole tape word left to right if the scanned cell is read AFTER
the part strictly left of the head (side L: its states after that part; side R: the reversed NFA, same
number of states).  A certificate format that reads the scanned cell as part of the side's word is a
different partition of the configuration and is NOT covered by these certificates.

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

Argument: suppose A has <= N < n states.  By (1) each C_i has a representation u_i . r_i in L; by (3)
fix a state s_i in A(u_i) with (s_i, r_i) in R.  Two of the n states coincide, s_x = s_y (x < y).  This
state lies in A(u_x) and in A(u_y), so u_x . r_y and u_y . r_x are in L by (3).  These words represent
the two crossings of C_x and C_y (u_y represents C_y's side part, r_x C_x's rest, and the crossing is
defined cell by cell from exactly these two parts).  The witness for the pair says one of the two
crossings halts, contradicting (2).  Nothing is assumed about R, so the bound holds whatever the
certificate uses for the rest of the configuration.

Format v2 (cuts; generalises v1 and the pumping bounds of check_lb.py):
  {"format": "ctl-fool-v2", "machine": M, "side": "L"|"R", "vertices": [[t_0, j_0], ...], "N": n - 1,
   "witnesses": [[x, y, dir, s, t], ...]}
Work in the frame of side L (for side R mirror every configuration and the machine: cell x -> -x,
L <-> R; mirroring preserves runs and halting).  For the configuration C after t_i steps let W_i be its
LEFT WORD: the cells from its leftmost nonzero cell left of the head up to the cell left of the head
(empty if there is none).  Vertex [t_i, j_i] is a CUT of W_i j_i cells left of the head, 0 <= j_i <=
|W_i| (a cut inside every representation, as every representation's left part contains W_i).  The
splice "prefix of vertex a + rest of vertex b" is the configuration whose left word is
W_a[: |W_a| - j_a] + W_b[|W_b| - j_b :] and whose head cell, right part and state are C_b's.  Witness
[x, y, dir, s, t]: dir 0 = prefix of x + rest of y, dir 1 = prefix of y + rest of x; it halts after
exactly s steps.  t (default 1) may exceed 1 only if both vertices are cuts of the same configuration
and the prefix vertex's cut is right of the rest vertex's cut (the splice duplicates the segment
between the cuts); then the segment is inserted t times instead of once.
Argument: fix for every vertex's configuration a representation in L and an accepting choice of the
automaton's run on its left part (by (1) and (3)); the state of a vertex is the run's state at its cut.
With <= N < n states two vertices a, b share a state.  Then the run up to a's cut followed by b's run
from b's cut is an accepting run on (representation of) the splice prefix(a) + rest(b), and vice versa,
so both splices are in L.  If a and b cut the same configuration and the segment between the cuts is
read from that state back to that state, the segment can be repeated any number of times.  Every pair
has a halting witness: contradiction with (2).  v1 is the special case j = 0 for every vertex.

Format v3 (blocks; ctl-macro-v1 with block size k): as v2 plus "k" and "grid" g (0 <= g < k):
blocks are [g + k*i, g + k*i + k) in absolute cell coordinates (start cell 0).  Every vertex step must
be a BLOCK CROSSING (t >= 1 and the head is in a different block after step t than after step t-1)
when k > 1; such configurations are macro boundaries of every ctl-macro-v1 certificate with block
size k, this grid and start at or before the step (in ctl-macro-v1 the grid is fixed by the start: the
head is on the left-most / right-most cell of its block then).  The left word is made of whole blocks:
from the block of the leftmost nonzero cell left of the head BLOCK up to the head block (exclusive);
cuts j count blocks; the rest is the head block, the right part, the head's offset in its block and
the state.  The splice keeps b's block alignment.  Side R: mirror (cell x -> -x, grid offset
(1 - g) mod k).  The argument is the one of v2 with the left DFA reading blocks.  The statement is
then: no ctl-macro-v1 certificate with block size k and this grid (start <= the first vertex step)
whose left (right) DFA has <= N states.  A bound for ALL certificates with block size k needs one
certificate per grid offset (take the minimum).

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
    if c.get("format") == "ctl-fool-v2":
        return check_v2(c)
    if c.get("format") == "ctl-fool-v3":
        return check_v3(c)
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


def check_v2(c):
    delta = parse_machine(c["machine"])
    side = c["side"]
    verts = [(int(v[0]), int(v[1])) for v in c["vertices"]]
    n, N = len(verts), int(c["N"])
    if side not in ("L", "R") or n < 2 or N < 1 or N > n - 1 or any(t < 0 or j < 0 for t, j in verts):
        return False, "bad fields"
    if side == "R":   # mirror the machine; configurations are mirrored below
        delta = {k: (None if v is None else (v[0], -v[1], v[2])) for k, v in delta.items()}
    want = sorted(set(t for t, _ in verts))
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
        cells = {x - pos: v for x, v in tape.items() if v}
        lnz = min([x for x in cells if x < 0], default=0)
        word = [cells.get(x, 0) for x in range(lnz, 0)]
        confs[tt] = (word, {x: v for x, v in cells.items() if x >= 0}, q)
    if delta[q, tape.get(pos, 0)] is None:
        return False, "configuration at step %d is halting" % t
    for t_, j in verts:
        if j > len(confs[t_][0]):
            return False, "cut %d beyond the left word (length %d) of step %d" % (j, len(confs[t_][0]), t_)
    cover = set()
    for wit in c["witnesses"]:
        if len(wit) not in (4, 5):
            return False, "bad witness %r" % (wit,)
        x, y, d, s = int(wit[0]), int(wit[1]), int(wit[2]), int(wit[3])
        rep = int(wit[4]) if len(wit) > 4 else 1
        if not (0 <= x < y < n) or d not in (0, 1) or s < 0 or rep < 1:
            return False, "bad witness %r" % (wit,)
        a, b = (x, y) if d == 0 else (y, x)      # prefix of a, rest of b
        (ta, ja), (tb, jb) = verts[a], verts[b]
        wa, _, _ = confs[ta]
        wb, rest, qb = confs[tb]
        ia, ib = len(wa) - ja, len(wb) - jb
        if rep > 1:
            if not (ta == tb and ia > ib):
                return False, "repetition only for a duplication within one configuration %r" % (wit,)
            seg = wa[ib:ia]
            word = wa[:ia] + seg * (rep - 1) + wb[ib:]
        else:
            word = wa[:ia] + wb[ib:]
        cells = dict(rest)
        for i, v in enumerate(word):
            cells[i - len(word)] = v
        if not halts_after_exactly(delta, cells, 0, qb, s):
            return False, "splice (prefix of %d, rest of %d, t=%d) does not halt after exactly %d steps" % (a, b, rep, s)
        cover.add((x, y))
    missing = [(x, y) for x in range(n) for y in range(x + 1, n) if (x, y) not in cover]
    if missing:
        return False, "no witness for pairs %r" % missing[:5]
    return True, ("VALID: no closed language containing the configuration at step %d with a %s automaton "
                  "of <= %d states (reading the %s part)" % (min(want), side, N,
                                                             "left" if side == "L" else "right"))


def check_v3(c):
    delta = parse_machine(c["machine"])
    side = c["side"]
    k, g0 = int(c["k"]), int(c["grid"])
    verts = [(int(v[0]), int(v[1])) for v in c["vertices"]]
    n, N = len(verts), int(c["N"])
    if side not in ("L", "R") or n < 2 or N < 1 or N > n - 1 or any(t < 0 or j < 0 for t, j in verts):
        return False, "bad fields"
    if k < 1 or not (0 <= g0 < k):
        return False, "bad k / grid"
    g = g0
    if side == "R":   # mirror: cell x -> -x; block [g+k*i, g+k*i+k) -> [-g-k*i-k+1, -g-k*i+1)
        delta = {kk: (None if v is None else (v[0], -v[1], v[2])) for kk, v in delta.items()}
        g = (1 - g0) % k
    blk = lambda x: (x - g) // k
    want = sorted(set(t for t, _ in verts))
    if k > 1 and want[0] < 1:
        return False, "step 0 is not a block crossing"
    confs = {}
    tape, pos, q, t, prev = {}, 0, 0, 0, None
    for tt in want:
        while t < tt:
            tr = delta[q, tape.get(pos, 0)]
            if tr is None:
                return False, "machine halts at step %d, before step %d" % (t, tt)
            tape[pos] = tr[0]
            prev = pos
            pos += tr[1]
            q = tr[2]
            t += 1
        if k > 1 and blk(prev) == blk(pos):
            return False, "step %d is not a block crossing for this grid" % tt
        hbs = g + k * blk(pos)                      # first cell of the head block
        nzl = [x for x, v in tape.items() if v and x < hbs]
        l0 = g + k * blk(min(nzl)) if nzl else hbs
        word = [tape.get(x, 0) for x in range(l0, hbs)]
        rest = {x - hbs: v for x, v in tape.items() if v and x >= hbs}
        confs[tt] = (word, rest, pos - hbs, q)
    if delta[q, tape.get(pos, 0)] is None:
        return False, "configuration at step %d is halting" % t
    for t_, j in verts:
        if j * k > len(confs[t_][0]):
            return False, "cut %d blocks beyond the left word (%d blocks) of step %d" % (j, len(confs[t_][0]) // k, t_)
    cover = set()
    for wit in c["witnesses"]:
        if len(wit) not in (4, 5):
            return False, "bad witness %r" % (wit,)
        x, y, d, s = int(wit[0]), int(wit[1]), int(wit[2]), int(wit[3])
        rep = int(wit[4]) if len(wit) > 4 else 1
        if not (0 <= x < y < n) or d not in (0, 1) or s < 0 or rep < 1:
            return False, "bad witness %r" % (wit,)
        a, b = (x, y) if d == 0 else (y, x)      # prefix of a, rest of b
        (ta, ja), (tb, jb) = verts[a], verts[b]
        wa = confs[ta][0]
        wb, rest, hoff, qb = confs[tb]
        ia, ib = len(wa) - ja * k, len(wb) - jb * k
        if rep > 1:
            if not (ta == tb and ia > ib):
                return False, "repetition only for a duplication within one configuration %r" % (wit,)
            word = wa[:ia] + wa[ib:ia] * (rep - 1) + wb[ib:]
        else:
            word = wa[:ia] + wb[ib:]
        cells = dict(rest)
        for i, v in enumerate(word):
            cells[i - len(word)] = v
        if not halts_after_exactly(delta, cells, hoff, qb, s):
            return False, "splice (prefix of %d, rest of %d, t=%d) does not halt after exactly %d steps" % (a, b, rep, s)
        cover.add((x, y))
    missing = [(x, y) for x in range(n) for y in range(x + 1, n) if (x, y) not in cover]
    if missing:
        return False, "no witness for pairs %r" % missing[:5]
    return True, ("VALID: no ctl-macro-v1 certificate with k=%d, grid %d, start <= %d and a %s DFA of <= %d "
                  "states" % (k, g0, min(want), "left" if side == "L" else "right", N))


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
