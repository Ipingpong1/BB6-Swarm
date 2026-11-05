#!/usr/bin/env python3
"""
check_ctl.py -- standalone checker for macro-block closed-tape-language (CTL) certificates.

Usage:
    python3 check_ctl.py CERT.json [CERT2.json ...]       # prints "<machine> VALID|INVALID <reason>"
    python3 check_ctl.py --jsonl FILE.jsonl              # one certificate object per line

This file deliberately imports nothing from the search code (only the Python standard library),
so it can be audited on its own.  Everything needed to judge soundness is in this file.

------------------------------------------------------------------------------------------------
Machine format: bbchallenge standard text, e.g. "1RB1RF_1LC1LB_1RD1LD_1RE0RA_---0LB_0LF0RC".
State i (A=0, B=1, ...) has two 3-character transitions (read 0, read 1): write symbol, move
(L/R), next state.  "---" (or a next-state letter outside the machine, e.g. Z/H) means HALT.
Start: all-0 tape, state A.

------------------------------------------------------------------------------------------------
Certificate (JSON object):
  "format":  "ctl-macro-v1"
  "machine": machine text
  "k":       block size (>= 1).  The tape is cut into blocks of k cells at fixed absolute
             positions.  A block is a k-cell word; its letter index is int(word, 2) with the
             LEFTMOST cell as the most significant bit.
  "start":   {"steps": T0, "side": "L"|"R"}   (see START below)
  "left":    left DFA, list of rows; left[s][a] = successor of state s on block letter a.
             Initial state 0.  It reads the blocks LEFT of the head block, from the left end
             towards the head.
  "right":   right DFA, same shape; initial state 0.  It reads the blocks RIGHT of the head
             block, from the RIGHT end towards the head (i.e. it reads the reversed word).
  "accept":  list of [s, q, side, a, r]: accepted tuples, s = left-DFA state, q = TM state (0..),
             side = 0 (head on the LEFTMOST cell of the head block) or 1 (head on the RIGHTMOST
             cell), a = head-block letter, r = right-DFA state.

Macro configurations ("words"):  W = (u, h, v) with u, v finite lists of block letters and
h = (q, side, a).  W represents the TM configuration whose tape is ...000 u a v 000... (blocks
laid out at their absolute positions; everything outside is 0), head in state q on the left-most
(side 0) or right-most (side 1) cell of block a.
The language of the certificate is
     L = { (u, h, v) : (lam(u), h, rho(v)) in ACCEPT },
lam(u) = left-DFA state after reading u left-to-right from 0,
rho(v) = right-DFA state after reading v right-to-left from 0.

Macro step of a head symbol h = (q, side, a): run the TM inside the block, starting at the
cell given by side, until the head leaves the block.  Exactly one of:
  HALT   - an undefined transition is reached inside the block;
  LOOP   - a (state, position, block-contents) triple repeats: the TM stays inside the block
           forever and therefore never halts;
  EXIT R - head leaves to the right, in state q2, leaving the block as a2;
  EXIT L - head leaves to the left,  in state q2, leaving the block as a2.
Word-level macro step (the tape is extended by an all-0 block when the head leaves the word):
  EXIT R: (u, h, x v')   -> (u a2, (q2, 0, x), v')       (u, h, [])     -> (u a2, (q2, 0, 0), [])
  EXIT L: (u' y, h, v)   -> (u', (q2, 1, y), a2 v)       ([], h, v)     -> ([], (q2, 1, 0), a2 v)
Each word-level step is exactly what the TM does (one or more TM steps), so the represented
configuration of the successor word is the TM's configuration after those steps.

Conditions checked (Reach_L / Reach_R = DFA states reachable from 0):
  (HALT)  for h with HALT: (s, h, r) not in ACCEPT for all s in Reach_L, r in Reach_R.
  (R)     for h with EXIT R to (q2, a2), all s in Reach_L, r in Reach_R, block letters x:
             (s, h, dR(r, x)) in ACCEPT  =>  (dL(s, a2), (q2, 0, x), r) in ACCEPT
          and (empty right side) for all s in Reach_L:
             (s, h, 0) in ACCEPT  =>  (dL(s, a2), (q2, 0, 0), 0) in ACCEPT
  (L)     for h with EXIT L to (q2, a2), all s, r, y:
             (dL(s, y), h, r) in ACCEPT  =>  (s, (q2, 1, y), dR(r, a2)) in ACCEPT
          and (empty left side) for all r in Reach_R:
             (0, h, r) in ACCEPT  =>  (0, (q2, 1, 0), dR(r, a2)) in ACCEPT
  (START) simulate T0 TM steps from the blank tape (must not halt); cut the resulting tape into
          blocks aligned so that the head is on the left-most (side L) / right-most (side R) cell
          of its block; u = blocks from the left-most block containing a 1 (if any, left of the
          head block) up to the head block, v likewise on the right.  Require (u, h, v) in L.
  (LOOP head symbols need no condition: from such a configuration the TM never halts.)

Soundness: (R)/(L) say exactly that L is closed under the word-level macro step (every word in
L is (u,h,v) with s = lam(u') etc. ranging over reachable states, so the quantification above is
exhaustive).  By induction every macro configuration reached from the START word is in L, so it
is never HALT; each macro step is >= 1 TM step; if a LOOP symbol is reached the TM runs forever
inside one block.  Hence the TM never halts from the blank tape.
------------------------------------------------------------------------------------------------
"""
import json
import sys


def parse_machine(text):
    text = text.strip()
    groups = text.split("_")
    nstates = len(groups)
    delta = {}
    for q, g in enumerate(groups):
        if len(g) != 6:
            raise ValueError("bad machine group %r" % g)
        for b in range(2):
            t = g[3 * b: 3 * b + 3]
            if t[0] not in "01" or t[1] not in "LR":
                if "-" in t or t[2] in "ZH":
                    delta[(q, b)] = None
                    continue
                raise ValueError("bad transition %r" % t)
            nq = ord(t[2]) - ord("A")
            if t[2] == "-" or nq < 0 or nq >= nstates:
                delta[(q, b)] = None  # halting transition
            else:
                delta[(q, b)] = (int(t[0]), 1 if t[1] == "R" else -1, nq)
    return nstates, delta


def block_bits(a, k):
    """letter index -> list of k cells, leftmost cell first"""
    return [(a >> (k - 1 - i)) & 1 for i in range(k)]


def bits_block(cells):
    a = 0
    for c in cells:
        a = 2 * a + c
    return a


def macro_step(delta, k, q, side, a):
    """Returns ('HALT',), ('LOOP',), ('R', q2, a2) or ('L', q2, a2)."""
    cells = block_bits(a, k)
    pos = 0 if side == 0 else k - 1
    seen = set()
    while True:
        key = (q, pos, tuple(cells))
        if key in seen:
            return ("LOOP",)
        seen.add(key)
        tr = delta[(q, cells[pos])]
        if tr is None:
            return ("HALT",)
        w, d, nq = tr
        cells[pos] = w
        pos += d
        q = nq
        if pos >= k:
            return ("R", q, bits_block(cells))
        if pos < 0:
            return ("L", q, bits_block(cells))


def reachable(dfa):
    seen = {0}
    stack = [0]
    while stack:
        s = stack.pop()
        for t in dfa[s]:
            if t not in seen:
                seen.add(t)
                stack.append(t)
    return sorted(seen)


def start_word(nstates, delta, k, steps, side):
    """Simulate `steps` TM steps from blank; return (u, (q, side, a), v) or raise."""
    tape = {}
    pos, q = 0, 0
    for _ in range(steps):
        b = tape.get(pos, 0)
        tr = delta[(q, b)]
        if tr is None:
            raise ValueError("machine halts during the start prefix")
        w, d, nq = tr
        tape[pos] = w
        pos += d
        q = nq
    base = pos if side == 0 else pos - (k - 1)   # first cell of the head block

    def blk(i):  # block index i relative to head block
        return bits_block([tape.get(base + i * k + j, 0) for j in range(k)])

    ones = [p for p, c in tape.items() if c == 1]
    lo = min([(p - base) // k for p in ones] + [0])
    hi = max([(p - base) // k for p in ones] + [0])
    u = [blk(i) for i in range(lo, 0)]
    v = [blk(i) for i in range(1, hi + 1)]
    return u, (q, side, blk(0)), v


def check(cert):
    """Return (ok: bool, reason: str)."""
    try:
        if cert.get("format") != "ctl-macro-v1":
            return False, "unknown format"
        nstates, delta = parse_machine(cert["machine"])
        k = int(cert["k"])
        if k < 1 or k > 16:
            return False, "bad k"
        A = 1 << k
        left, right = cert["left"], cert["right"]
        for dfa in (left, right):
            if not isinstance(dfa, list) or len(dfa) == 0:
                return False, "empty dfa"
            for row in dfa:
                if len(row) != A or any((not isinstance(t, int)) or t < 0 or t >= len(dfa) for t in row):
                    return False, "bad dfa row"
        acc = set()
        for e in cert["accept"]:
            s, q, side, a, r = (int(x) for x in e)
            if not (0 <= s < len(left) and 0 <= q < nstates and side in (0, 1) and 0 <= a < A and 0 <= r < len(right)):
                return False, "bad accept entry %r" % (e,)
            acc.add((s, q, side, a, r))
        RL, RR = reachable(left), reachable(right)
        heads = [(q, side, a) for q in range(nstates) for side in (0, 1) for a in range(A)]
        for h in heads:
            res = macro_step(delta, k, *h)
            if res[0] == "LOOP":
                continue
            if res[0] == "HALT":
                for s in RL:
                    for r in RR:
                        if (s,) + h + (r,) in acc:
                            return False, "HALT: halting head %r accepted (s=%d r=%d)" % (h, s, r)
                continue
            d, q2, a2 = res
            if d == "R":
                for s in RL:
                    t = left[s][a2]
                    for r in RR:
                        for x in range(A):
                            if (s,) + h + (right[r][x],) in acc and (t, q2, 0, x, r) not in acc:
                                return False, "R-closure fails h=%r s=%d r=%d x=%d" % (h, s, r, x)
                    if (s,) + h + (0,) in acc and (t, q2, 0, 0, 0) not in acc:
                        return False, "R-closure (empty right) fails h=%r s=%d" % (h, s)
            else:
                for r in RR:
                    r2 = right[r][a2]
                    for s in RL:
                        for y in range(A):
                            if (left[s][y],) + h + (r,) in acc and (s, q2, 1, y, r2) not in acc:
                                return False, "L-closure fails h=%r s=%d r=%d y=%d" % (h, s, r, y)
                    if (0,) + h + (r,) in acc and (0, q2, 1, 0, r2) not in acc:
                        return False, "L-closure (empty left) fails h=%r r=%d" % (h, r)
        st = cert.get("start", {"steps": 0, "side": "L"})
        steps = int(st.get("steps", 0))
        side = {"L": 0, "R": 1}[st.get("side", "L")]
        if steps < 0 or steps > 10 ** 7:
            return False, "bad start steps"
        u, h, v = start_word(nstates, delta, k, steps, side)
        s = 0
        for x in u:
            s = left[s][x]
        r = 0
        for x in reversed(v):
            r = right[r][x]
        if (s,) + h + (r,) not in acc:
            return False, "START word not accepted"
        return True, "ok (k=%d, |left|=%d, |right|=%d, |accept|=%d)" % (k, len(left), len(right), len(acc))
    except Exception as ex:  # malformed certificate
        return False, "exception: %r" % (ex,)


def main(argv):
    certs = []
    if len(argv) >= 2 and argv[0] == "--jsonl":
        with open(argv[1]) as f:
            for line in f:
                line = line.strip()
                if line:
                    certs.append(json.loads(line))
    else:
        for p in argv:
            with open(p) as f:
                certs.append(json.load(f))
    bad = 0
    for c in certs:
        ok, why = check(c)
        bad += not ok
        print("%s %s %s" % (c.get("machine"), "VALID" if ok else "INVALID", why))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
