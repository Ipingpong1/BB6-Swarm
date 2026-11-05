"""s3-counters: block-macro accelerated simulator (exploration tool, NOT a checker).
Tape: two stacks of runs [block(tuple of k bits), count]; head sits between blocks facing one side.
Chain step: if crossing block b in state q (entering from the facing edge) exits on the far side in
state q, the whole run of b is converted at once.  Step counts are exact (python ints)."""
import sys

def parse(m):
    T = {}
    for s, part in enumerate(m.split('_')):
        for b in range(2):
            t = part[3 * b:3 * b + 3]
            T[(s, b)] = None if t[0] == '-' else (int(t[0]), 1 if t[1] == 'R' else -1, ord(t[2]) - 65)
    return T

class Accel:
    def __init__(self, m, k):
        self.T = parse(m); self.k = k
        self.L = []; self.R = []   # runs; L[-1] and R[-1] are adjacent to head
        self.q = 0; self.d = 1     # facing right: about to enter R[-1] from its left edge
        self.steps = 0; self.halted = None; self.cache = {}
        self.zero = (0,) * k
    def cross(self, q, b, d):
        key = (q, b, d)
        if key in self.cache: return self.cache[key]
        cells = list(b); k = self.k
        pos = 0 if d == 1 else k - 1; n = 0
        seen = set()
        while 0 <= pos < k:
            st = (q, pos, tuple(cells))
            if st in seen: self.cache[key] = ('loop',); return self.cache[key]
            seen.add(st)
            tr = self.T[(q, cells[pos])]
            if tr is None:
                self.cache[key] = ('halt', n, q, cells[pos]); return self.cache[key]
            w, mv, nq = tr; cells[pos] = w; pos += mv; q = nq; n += 1
        res = ('ok', tuple(cells), q, 1 if pos >= k else -1, n)
        self.cache[key] = res; return res
    def push(self, stack, b, c):
        if stack and stack[-1][0] == b: stack[-1][1] += c
        else: stack.append([b, c])
    def step(self):
        q, d = self.q, self.d
        src, dst = (self.R, self.L) if d == 1 else (self.L, self.R)
        if src: b, c = src[-1]
        else: b, c = self.zero, None   # infinite zeros
        r = self.cross(q, b, d)
        if r[0] == 'halt': self.halted = (self.steps + r[1], r[2], r[3]); return False
        if r[0] == 'loop': self.halted = ('LOOP',); return False
        _, nb, nq, nd, n = r
        if nq == q and nd == d and c is not None:   # chain over whole run
            src.pop(); self.push(dst, nb, c); self.steps += n * c; return True
        if c is not None:
            if c == 1: src.pop()
            else: src[-1][1] -= 1
        if nd == d: self.push(dst, nb, 1)
        else: self.push(src, nb, 1)
        self.q, self.d = nq, nd; self.steps += n
        return True
    def tape_str(self, maxrun=10**9):
        def runs(st): return ' '.join('%s^%d' % (''.join(map(str, b)), c) for b, c in st)
        return '%s %s%s %s' % (runs(self.L), '' if self.d == 1 else '<', 'ABCDEF'[self.q] + ('>' if self.d == 1 else ''),
                               runs(self.R[::-1]))

if __name__ == '__main__':
    m = sys.argv[1]; k = int(sys.argv[2]); maxit = int(sys.argv[3])
    a = Accel(m, k)
    for i in range(maxit):
        if not a.step(): print('STOP', a.halted); break
    print(a.steps, a.tape_str())

def watch(m, k, maxit, side='L', maxprint=50, maxlen=400, every=1):
    """print config whenever the head faces the infinite blank on `side` (L or R)."""
    a = Accel(m, k); n = 0; seen = 0
    for i in range(maxit):
        at = (side == 'L' and a.d == -1 and not a.L) or (side == 'R' and a.d == 1 and not a.R)
        if at:
            seen += 1
            if seen % every == 0:
                s = a.tape_str(); print(a.steps, s[:maxlen]); n += 1
                if n >= maxprint: return a
        if not a.step(): print('STOP', a.halted); return a
    return a
