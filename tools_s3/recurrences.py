#!/usr/bin/env python3
"""s3-counters: parameterized macro rules (as code) for the overflow-type holdouts, with an exhaustive checker.

Each entry: machine, one-parameter macro family (cfammap key), successor function f(N) -> N' or 'HALT', the
trajectory's first family value, and the verified range.  `verify` re-runs exact simulation (tools_s3/cfammap) for
every N in a range and compares with f -- an exhaustive one-step check of the macro rule on that range (evidence for
the general formula, not a proof for all N).  `orbit` iterates f from the trajectory's entry value.

usage:  python3 recurrences.py verify [Nmax]      python3 recurrences.py orbit [steps]"""
import sys, os, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))

def v2odd(x):
    s = 0
    while x % 2 == 0: x //= 2; s += 1
    return s, x

def trailing_ones(N):
    t = 0
    while (N >> t) & 1: t += 1
    return t, N >> (t + 1)

def f101957(N):
    t, m = trailing_ones(N)          # N = 2^(t+1) m + 2^t - 1
    if m == 0: return 'HALT'
    return ((1 << (t + 1)) + 3) * m + (1 << t) + t - 1

EXC144815 = {(2, 1): 25, (4, 1): 82, (6, 1): 301}
def f144815(N):
    t, m = trailing_ones(N)
    if m == 0: return 'HALT'
    if (t, m) in EXC144815: return EXC144815[(t, m)]
    if m == 1 and t > 6: return None   # unknown small exception
    return ((1 << (t + 1)) + 1) * m + (1 << t) + t + 1

def f31371(N):
    if N % 2 == 0: return (3 * N + 2) // 2
    s, u = v2odd(N + 3)
    if u == 1: return 'HALT'
    return ((2 ** (s + 1) + 1) * u + 2 * s - 1) // 2 + (2 if u == 3 else 0) - 3

EXC53489 = {1: 13, 3: 43, 5: 154}   # u = 3, odd s
def f53489(N):
    s, u = v2odd(N + 2)
    if u == 1: return 'HALT'
    if u == 3 and s % 2 == 1:
        return EXC53489.get(s)
    return ((2 ** (s + 1) + 1) * u + 2 * s - 3) // 2

F55875 = {1: (3, -4), 2: (6, -1), 3: (10, -3), 4: (20, 3), 5: (38, -3), 6: (96, 2), 7: (150, -3),
          8: (384, 5), 9: (598, -3), 10: (1536, 5), 11: (2390, -3)}
def f55875(N):
    s, u = v2odd(N + 4)
    if u == 1: return 'HALT'
    if s == 0: return (3 * u - 7) // 2
    if s not in F55875: return None
    a, b = F55875[s]; return a * u + b

MACHINES = [
    ('101957', '1RB1LA_1LC0RE_1LF1LD_0RB0LA_1RC1RE_---0LD', '0^inf <D 1^@ 0^inf', f101957, 5),
    ('144815', '1RB0RF_1RC1RF_1LD0LE_---1LC_1RA1LE_1LC1RB', '0^inf 1^@ C> 0^inf', f144815, 5),
    ('31371', '1RB1LA_0LC0RC_1LE1RD_1RE1RC_1LF0LA_---1LE', '0^inf <A 1^@ 0 1 0^inf', f31371, 4),
    ('53489', '1RB0RB_1LC1RE_1LF0LD_1RA1LD_1RC1RB_---1LC', '0^inf 1^@ B> 0^inf', f53489, 7),
    ('55875', '1RB0RF_0LC1RE_---1LD_1LE0LB_0RF0LD_1RD1RA', '0^inf <E (10)^@ 1 0^inf', f55875, 6),
]

def simulate(m, key, n0, n1, maxs=2000000000):
    r = subprocess.run([os.path.join(HERE, 'cfammap'), m, key, str(n0), str(n1), str(maxs)], capture_output=True, text=True)
    out = {}
    for l in r.stdout.splitlines():
        p = l.split()
        out[int(p[0])] = int(p[2]) if p[1] == '->' else p[1]
    return out

def verify(nmax):
    allok = True
    for mid, m, key, f, _ in MACHINES:
        sim = simulate(m, key, 3, nmax)
        bad = [(N, sim[N], f(N)) for N in sorted(sim) if f(N) is not None and sim[N] != f(N)]
        unk = [N for N in sim if f(N) is None]
        print('%-7s N=3..%d: %d agree, %d mismatches %s, %d outside formula domain' %
              (mid, nmax, len(sim) - len(bad) - len(unk), len(bad), bad[:5], len(unk)))
        allok &= not bad
    return allok

def orbit(steps):
    for mid, m, key, f, start in MACHINES:
        N = start; i = 0
        for i in range(steps):
            r = f(N)
            if r is None: print('%-7s stopped at macro step %d (class without formula), N has %d bits' % (mid, i, N.bit_length())); break
            if r == 'HALT': print('%-7s HALT branch reached at macro step %d (N=%d)' % (mid, i, N)); break
            N = r
        else:
            print('%-7s %d macro steps without halting, N has %d bits' % (mid, steps, N.bit_length()))

if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'verify'
    if cmd == 'verify': sys.exit(0 if verify(int(sys.argv[2]) if len(sys.argv) > 2 else 200) else 1)
    else: orbit(int(sys.argv[2]) if len(sys.argv) > 2 else 100000)
