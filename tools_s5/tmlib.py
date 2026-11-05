"""Minimal, dependency-free Turing machine utilities for s5-hand-proofs.

Machine format: standard bbchallenge text, e.g. 1RB1LD_1LC0RF_... (states A..F, symbols 0/1,
`---` = undefined transition = halt).

This module is used for *exploration* (snapshots / pattern guessing). The proof checkers in
tools_s5/ re-implement the single-step semantics independently on purpose (see check_*.py).
"""
import sys

def parse(m):
    rows = m.strip().split('_')
    T = {}
    for s, row in enumerate(rows):
        for r in range(2):
            tr = row[3*r:3*r+3]
            if tr[2] in '-Z' or tr == '---':
                T[(s, r)] = None
            else:
                T[(s, r)] = (int(tr[0]), 1 if tr[1] == 'R' else -1, ord(tr[2]) - 65)
    return T, len(rows)

def run(m, steps, callback=None, every=None):
    """Direct simulation from the blank tape. callback(t, tape, pos, state, lo, hi) is called
    whenever the head enters a never-visited cell (record) if every is None."""
    T, n = parse(m)
    N = 1 << 16
    tape = bytearray(N)
    off = N // 2
    pos = off; st = 0; lo = hi = pos
    t = 0
    while t < steps:
        tr = T[(st, tape[pos])]
        if tr is None:
            return ('HALT', t, tape, pos, st, lo, hi, off)
        w, d, ns = tr
        tape[pos] = w; pos += d; st = ns; t += 1
        if pos < 0 or pos >= len(tape):
            ext = len(tape)
            tape = bytearray(ext) + tape + bytearray(ext)
            pos += ext; lo += ext; hi += ext; off += ext
        if pos < lo:
            lo = pos
            if callback and every is None: callback(t, tape, pos, st, lo, hi, 'L')
        elif pos > hi:
            hi = pos
            if callback and every is None: callback(t, tape, pos, st, lo, hi, 'R')
        if every and t % every == 0 and callback:
            callback(t, tape, pos, st, lo, hi, '.')
    return ('RUN', t, tape, pos, st, lo, hi, off)

def rle(tape, lo, hi, pos, st, maxblk=8):
    """Greedy macro-compression of tape[lo..hi] into (block)^n tokens, with head marker [S>x]."""
    s = ''.join('01'[b] for b in tape[lo:hi+1])
    hp = pos - lo
    def comp(s):
        out = []; i = 0
        while i < len(s):
            best = (1, 1, s[i])
            for L in range(1, maxblk + 1):
                blk = s[i:i+L]
                if len(blk) < L: break
                c = 1
                while s[i + c*L: i + (c+1)*L] == blk: c += 1
                if c >= 2 and c * L > best[0]: best = (c * L, c, blk)
            cov, c, blk = best
            if c == 1 and out and not out[-1].startswith('('): out[-1] += blk
            else: out.append(blk if c == 1 else '(%s)^%d' % (blk, c))
            i += cov
        return ' '.join(out)
    return (comp(s[:hp]) + ' [%s>%s] ' % ('ABCDEF'[st], s[hp]) + comp(s[hp+1:])).strip()

def compress_simple(s):
    return s

if __name__ == '__main__':
    m = sys.argv[1]
    steps = int(float(sys.argv[2]))
    mode = sys.argv[3] if len(sys.argv) > 3 else 'L'
    lim = int(sys.argv[4]) if len(sys.argv) > 4 else 60
    cnt = [0]
    def cb(t, tape, pos, st, lo, hi, side):
        if side == mode or mode == 'B':
            cnt[0] += 1
            if cnt[0] <= lim:
                print(t, hi - lo + 1, side, rle(tape, lo, hi, pos, st))
    r = run(m, steps, cb)
    print(r[0], r[1])
