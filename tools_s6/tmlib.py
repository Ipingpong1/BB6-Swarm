"""Minimal TM library for the s6/s7 sessions (tools/tm.py was missing from the repo).

Machine format: bbchallenge standard text, e.g. 1RB1RF_1LC1LB_..., states A.., symbols 0/1,
'---' = undefined transition (halt).  Initial config: all-0 tape, state A (0), head at 0.
"""
import sys

def parse(m):
    """Return (nstates, table) where table[s][b] = (write, move(+1/-1), next) or None (halt)."""
    parts = m.strip().split('_')
    n = len(parts)
    table = []
    for p in parts:
        row = []
        for b in range(2):
            t = p[3 * b:3 * b + 3]
            if t[2] == '-' or t == '---':
                row.append(None)
            else:
                w = int(t[0]); mv = 1 if t[1] == 'R' else -1
                nx = ord(t[2]) - ord('A')
                if not (0 <= nx < n):
                    row.append(None)   # out-of-range state treated as halt (Z etc.)
                else:
                    row.append((w, mv, nx))
        table.append(row)
    return n, table

def load_holdouts(path='holdout.txt'):
    out = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            if len(parts) == 2:
                out.append((parts[0], parts[1]))
            else:
                out.append((str(len(out)), parts[0]))
    return out

class Sim:
    """Plain direct simulator with a growable list tape."""
    def __init__(self, m):
        self.n, self.T = parse(m)
        self.tape = bytearray(64)
        self.off = 32           # index of position 0
        self.pos = 0
        self.state = 0
        self.steps = 0
        self.halted = False
        self.lo = 0; self.hi = 0   # visited range (positions)

    def _ensure(self, p):
        i = p + self.off
        if i < 0:
            grow = max(len(self.tape), -i + 16)
            self.tape = bytearray(grow) + self.tape
            self.off += grow
        elif i >= len(self.tape):
            grow = max(len(self.tape), i - len(self.tape) + 16)
            self.tape = self.tape + bytearray(grow)

    def step(self):
        if self.halted:
            return False
        b = self.tape[self.pos + self.off]
        tr = self.T[self.state][b]
        if tr is None:
            self.halted = True
            return False
        w, mv, nx = tr
        self.tape[self.pos + self.off] = w
        self.pos += mv
        self._ensure(self.pos)
        if self.pos < self.lo: self.lo = self.pos
        if self.pos > self.hi: self.hi = self.pos
        self.state = nx
        self.steps += 1
        return True

    def run(self, nsteps):
        for _ in range(nsteps):
            if not self.step():
                break
        return self.halted

    def word(self, lo=None, hi=None):
        """Configuration as (left string, state, symbol under head, right string) over the visited range."""
        lo = self.lo if lo is None else lo
        hi = self.hi if hi is None else hi
        L = ''.join(str(self.tape[p + self.off]) for p in range(lo, self.pos))
        R = ''.join(str(self.tape[p + self.off]) for p in range(self.pos + 1, hi + 1))
        return L, self.state, self.tape[self.pos + self.off], R

def halts_within(m, limit):
    s = Sim(m)
    s.run(limit)
    return s.halted, s.steps

if __name__ == '__main__':
    m = sys.argv[1]; lim = int(sys.argv[2]) if len(sys.argv) > 2 else 10**6
    print(halts_within(m, lim))
