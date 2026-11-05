"""Soundness test sets (substitute for the missing tools/tm.py soundset/soundcheck).

  python3 tools_s6/soundset.py gen N OUT SEED [MINSTEPS MAXSTEPS]
      random 6-state machines that halt (from blank tape) after between MINSTEPS and MAXSTEPS
      steps (default 1..50, the PROBLEM.md weak set).  Halting is verified by direct simulation.
  python3 tools_s6/soundset.py check FILE [LIMIT]
      FILE lines: "<machine> <HALT|NONHALT|UNKNOWN>".  Every machine is re-simulated for LIMIT
      steps (default 10^7).  A NONHALT claim on a machine that halts = VIOLATION (exit code 1).
"""
import random, subprocess, sys, os

HERE = os.path.dirname(os.path.abspath(__file__))
FASTSIM = os.path.join(HERE, 'fastsim')

def rand_machine(rng, n=6):
    # random table; exactly one undefined transition (halt), never in A0 (else halts at step 1)
    cells = [(s, b) for s in range(n) for b in range(2)]
    halt_cell = rng.choice(cells[1:])
    parts = []
    for s in range(n):
        p = ''
        for b in range(2):
            if (s, b) == halt_cell:
                p += '---'
            else:
                p += str(rng.randint(0, 1)) + rng.choice('LR') + chr(ord('A') + rng.randrange(n))
        parts.append(p)
    return '_'.join(parts)

def fast_halt_steps(machines, limit):
    inp = '\n'.join(machines) + '\n'
    out = subprocess.run([FASTSIM, 'halt', str(limit)], input=inp, capture_output=True, text=True, check=True).stdout
    res = {}
    for line in out.split('\n'):
        if line.strip():
            m, h, w = line.split()
            res[m] = int(h)
    return res

def gen(N, out, seed, lo=1, hi=50):
    rng = random.Random(seed)
    found = []
    seen = set()
    while len(found) < N:
        batch = [rand_machine(rng) for _ in range(20000)]
        res = fast_halt_steps(batch, hi)
        for m in batch:
            h = res[m]
            if h != -1 and lo <= h <= hi and m not in seen:
                seen.add(m); found.append((m, h))
                if len(found) >= N:
                    break
    with open(out, 'w') as f:
        for m, h in found:
            f.write(m + '\n')
    hs = sorted(h for _, h in found)
    print(f'wrote {len(found)} halting machines to {out}; halt steps min {hs[0]} median {hs[len(hs)//2]} max {hs[-1]}')

def check(path, limit=10**7):
    claims = []
    with open(path) as f:
        for line in f:
            p = line.split()
            if len(p) >= 2:
                claims.append((p[0], p[1]))
    res = fast_halt_steps([m for m, _ in claims], limit)
    viol = 0; counts = {}
    for m, c in claims:
        counts[c] = counts.get(c, 0) + 1
        h = res[m]
        if c == 'NONHALT' and h != -1:
            viol += 1
            print(f'VIOLATION: {m} claimed NONHALT but halts at step {h}')
        if c == 'HALT' and h == -1:
            print(f'unverified HALT (no halt within {limit}): {m}')
    print(f'{len(claims)} claims {counts}; violations: {viol}')
    return viol

if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'gen':
        N, out, seed = int(sys.argv[2]), sys.argv[3], int(sys.argv[4])
        lo = int(sys.argv[5]) if len(sys.argv) > 5 else 1
        hi = int(sys.argv[6]) if len(sys.argv) > 6 else 50
        gen(N, out, seed, lo, hi)
    elif cmd == 'check':
        lim = int(sys.argv[3]) if len(sys.argv) > 3 else 10**7
        sys.exit(1 if check(sys.argv[2], lim) else 0)
