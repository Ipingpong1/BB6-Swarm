"""Diagnostic for ASC failures: search for a HALTING configuration that has an OBSERVED shape and
counts close to observed ones (perturbations).  If found, the machine avoids halting only because of
the arithmetic of the counts it actually reaches (Collatz-like signature), not local tape structure.
usage: witness.py MACHINE K"""
import sys, os, random, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tmlib import parse
from asc import concrete_run, prove, candidates, var_names, MOD

def run_from(T, q, d, Lruns, Rruns, k, limit=200000):
    """Lruns/Rruns: lists of (block, count) from the head outward. Head on first cell of facing block."""
    left = []
    for b, c in reversed(Lruns): left.extend(list(b) * c)
    right = []
    for b, c in Rruns: right.extend(list(b) * c)
    tape = {}
    for i, x in enumerate(reversed(left)): tape[-1 - i] = x   # left[...] ends adjacent to head
    pos = 0
    if d == 'R':
        for i, x in enumerate(right): tape[i] = x
        pos = 0
    else:
        for i, x in enumerate(right): tape[i] = x
        pos = -1
    for t in range(limit):
        b = tape.get(pos, 0); tr = T[q][b]
        if tr is None: return t + 1
        tape[pos] = tr[0]; pos += tr[1]; q = tr[2]
    return None

def consistent(sh, obs_list, c):
    """c satisfies every mined candidate constraint and residue set of this shape."""
    vs = var_names(sh); val = dict(zip(vs, c))
    for co, k0 in candidates(sh, obs_list):
        if sum(a * val[v] for v, a in co) + k0 < 0: return False
    for i in range(len(vs)):
        if c[i] % MOD not in {o[i] % MOD for o in obs_list}: return False
    return True

def search(m, k, max_try=3000, seed=1, strict=True):
    ns, T = parse(m)
    obs, st = concrete_run(T, k, max_macro=100000)
    rng = random.Random(seed)
    shapes = list(obs.keys()); rng.shuffle(shapes)
    tries = 0
    for sh in shapes:
        q, d, Lb, Rb = sh
        for o in obs[sh][:5]:
            for _ in range(4):
                tries += 1
                if tries > max_try: return None
                c = [max(1, x + rng.choice([-24, -12, 0, 12, 24])) for x in o]
                if strict and not consistent(sh, obs[sh], c): continue
                Lr = list(zip(Lb, c[:len(Lb)])); Rr = list(zip(Rb, c[len(Lb):]))
                h = run_from(T, q, d, Lr, Rr, k)
                if h is not None:
                    return {'shape': sh, 'observed_counts': o, 'witness_counts': c, 'halts_after': h}
    return None

if __name__ == '__main__':
    m, k = sys.argv[1], int(sys.argv[2])
    print(search(m, k))
