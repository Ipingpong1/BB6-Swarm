#!/usr/bin/env python3
"""
check_lb.py -- checker for "ctl-lb-v1" LOWER-BOUND certificates (standard library only).

A ctl-lb-v1 certificate does NOT decide a machine.  It proves that a whole class of closed-tape-language
certificates cannot exist for it:

    no set L of configurations that (1) contains the configuration reached after T0 steps from the
    blank tape, (2) is closed under the step relation, (3) contains no halting configuration, and
    (4) is recognised with the help of a finite automaton (DFA or NFA) with <= N states that reads the
    part of the tape LEFT of the head from its left end (side "L"), resp. the part RIGHT of the head
    from its right end (side "R"), whatever else the recogniser uses for the rest of the configuration.

(4) covers FAR / MITM-DFA style certificates and ctl-macro-v1 with k = 1 (left resp. right DFA).

Block version (fields "k" > 1 and "grid" g, 0 <= g < k): blocks are [g + k*j, g + k*j + k) relative to
the start cell; the statement is then about ctl-macro-v1 certificates with block size k whose block grid
is that one and whose start is at or before step T0, with a left (right) DFA over k-blocks of <= N
states.  Step T0 must be a block crossing (a macro boundary of every such certificate), the run must
lie strictly outside the head block, pumps are by multiples of lam = lcm(|w|, k) cells, and N <= f =
number of complete lam-periods of full blocks inside the run.  (Inserting t*d*lam pattern cells at the
run's right end turns the block word P U^f V S into P U^(f+t*d) V S, U = one period of lam/k blocks;
removing d*lam cells gives P U^(f-d) V S; the pumping argument is then the same over blocks.)

Format:
  {"format": "ctl-lb-v1", "machine": M, "T0": steps, "side": "L"|"R",
   "run_start": offset of the run's first cell relative to the head cell, "w": "01..", "e": copies,
   "N": bound, "witnesses": [[d, "+"|"-", s, t], ...]}
Witness [d, sign, s, t] (t defaults to 1): the configuration with the run changed to e+t*d (sign +,
t >= 1) resp. e-d (sign -, t must be 1) copies of w (inserted / removed at the run's right end; cells
beyond shift, the head with them if it is beyond) halts after exactly s steps (step s+1 would use an
undefined transition).

Checked here:
  * the machine runs T0 steps from blank without halting;
  * the tape after T0 steps holds w^e at [head+run_start, head+run_start+e|w|) and the run lies strictly
    on the claimed side of the head, and a nonzero cell lies at or beyond the run's outer end (side L:
    at or left of its first cell; side R: at or right of its last cell), so the whole run lies inside
    every finite word that represents the configuration (such a word is contiguous and contains the
    head and every nonzero cell);
  * N <= e, and every d in 1..N has a witness (and e-d >= 0 for "-");
  * every witness configuration halts after exactly the claimed number of steps.
Argument (pumping lemma): let the automaton have n <= N states and take an accepting run on the
configuration (exists: the configuration is in L).  As e >= N >= n, two of its states after p w^0 ..
p w^n coincide: a loop reading w^d with 1 <= d <= n starts after p w^i, i + d <= n <= e.  Repeating
the loop t more times (t >= 1) or removing it once gives accepting runs for p w^(e+t*d) s and
p w^(e-d) s, so these configurations are in L, and so is everything they reach.  The witness for
this d halts, contradicting (2)+(3).  Works for DFAs and NFAs alike.

    python3 check_lb.py CERT.json | --jsonl FILE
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


def run(delta, tape, pos, q, steps):
    """simulate at most `steps` steps; returns ('HALT', s) if the transition at step s+1 is undefined
    (s steps were executed), else ('RUN', pos, q)."""
    for s in range(steps):
        tr = delta[q, tape.get(pos, 0)]
        if tr is None:
            return ("HALT", s)
        tape[pos] = tr[0]
        pos += tr[1]
        q = tr[2]
    if delta[q, tape.get(pos, 0)] is None:
        return ("HALT", steps)
    return ("RUN", pos, q)


def check(c):
    if c.get("format") != "ctl-lb-v1":
        return False, "format"
    delta = parse_machine(c["machine"])
    T0, side, rs, w, e, N = int(c["T0"]), c["side"], int(c["run_start"]), c["w"], int(c["e"]), int(c["N"])
    k, g = int(c.get("k", 1)), int(c.get("grid", 0))
    if side not in ("L", "R") or not w or any(ch not in "01" for ch in w) or e < 1 or N < 1 or T0 < 0:
        return False, "bad fields"
    if k < 1 or not (0 <= g < k) or (k > 1 and T0 < 1):
        return False, "bad k / grid"
    blk = lambda x: (x - g) // k
    if k > 1:   # step T0 must be a block crossing
        tp = {}
        rp = run(delta, tp, 0, 0, T0 - 1)
        if rp[0] == "HALT":
            return False, "machine halts before T0"
        tape0 = {}
        r0 = run(delta, tape0, 0, 0, T0)
        if r0[0] == "HALT" or blk(rp[1]) == blk(r0[1]):
            return False, "step T0 is not a block crossing for this grid"
    tape = {}
    r = run(delta, tape, 0, 0, T0)
    if r[0] == "HALT" and r[1] < T0:
        return False, "machine halts before T0"
    if r[0] == "HALT":       # halts exactly at T0: the configuration is halting, nothing to bound
        return False, "configuration at T0 is halting"
    _, pos, q = r
    p = len(w)
    a = pos + rs               # first cell of the run
    b = a + e * p              # one past the last cell
    for i in range(e * p):
        if tape.get(a + i, 0) != int(w[i % p]):
            return False, "run not on tape at offset %d" % i
    nz = [x for x, v in tape.items() if v]
    if side == "L":
        if not b <= pos:
            return False, "run not strictly left of the head"
        if not any(x <= a for x in nz):      # the run's first cell lies in every representation
            return False, "no nonzero cell at or left of the run start"
    else:
        if not a > pos:
            return False, "run not strictly right of the head"
        if not any(x >= b - 1 for x in nz):  # the run's last cell lies in every representation
            return False, "no nonzero cell at or right of the run end"
    lam = p * k // __import__("math").gcd(p, k)
    if k > 1:
        hbs = g + k * blk(pos)
        if side == "L" and not b <= hbs:
            return False, "run not strictly left of the head block"
        if side == "R" and not a >= hbs + k:
            return False, "run not strictly right of the head block"
        a2 = g + k * (-((-(a - g)) // k))      # first block start >= a
        b2 = g + k * ((b - g) // k)            # last block end <= b
        f = (b2 - a2) // lam if b2 > a2 else 0
    else:
        f = e
    if N > f:
        return False, "N > number of complete periods (%d)" % f
    cover = {}
    for wit in c["witnesses"]:
        d, sg, s = int(wit[0]), wit[1], int(wit[2])
        t = int(wit[3]) if len(wit) > 3 else 1
        if not (1 <= d <= N) or sg not in "+-" or s < 0 or t < 1:
            return False, "bad witness %r" % (wit,)
        if sg == "-" and t != 1:
            return False, "a '-' witness must have t = 1"
        if sg == "-" and d * lam > e * p:
            return False, "witness removes more copies than exist"
        dp = t * d * lam
        t2 = {}
        if sg == "+":   # p w^e s  ->  p w^(e+d) s : insert w^d at b, cells >= b move right by dp
            for x, v in tape.items():
                t2[x if x < b else x + dp] = v
            for i in range(dp):
                t2[b + i] = int(w[i % p])
            shift = dp
        else:           # p w^e s  ->  p w^(e-d) s : drop cells [b-dp, b), cells >= b move left by dp
            for x, v in tape.items():
                if x < b - dp:
                    t2[x] = v
                elif x >= b:
                    t2[x - dp] = v
            shift = -dp
        hpos = pos + shift if pos >= b else pos
        rr = run(delta, t2, hpos, q, s)
        if rr != ("HALT", s):
            return False, "witness d=%d%s t=%d does not halt after exactly %d steps (%r)" % (d, sg, t, s, rr[:2])
        cover[d] = True
    missing = [d for d in range(1, N + 1) if d not in cover]
    if missing:
        return False, "no witness for d in %r" % missing[:10]
    if k > 1:
        return True, ("VALID: no ctl-macro-v1 certificate with k=%d, grid %d, start <= %d and a %s DFA of "
                      "<= %d states" % (k, g, T0, "left" if side == "L" else "right", N))
    return True, "VALID: no closed language with a %s automaton of <= %d states (reading the %s part)" % (
        side, N, "left" if side == "L" else "right")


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
