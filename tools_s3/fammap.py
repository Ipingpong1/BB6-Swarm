#!/usr/bin/env python3
"""s3-counters: tabulate the macro map of a configuration family by exact simulation.
family = abstract key (edge-event shape with '@' exponents), e.g.  "0^inf <D 1^@ 0^inf".
For each parameter vector, run fastsim from the instance until the next edge event whose abstract key is
in `targets` (default: the family itself); print  params -> (key, exps, steps) or HALT.
usage: fammap.py <machine> "<key>" <range spec, e.g. 3-40> [maxops] [target keys separated by |]"""
import sys, os, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fastsim import Sim, all_words, Halted, canon
from autoshape import abstract
from sweep import instance

def step_family(m, key, exps, targets, maxops=2000000, thr=1):
    s = Sim(m, all_words(2)); L, R, q, d = instance(key, exps)
    s.L = [list(x) for x in L]; s.R = [list(x) for x in R]; s.q = q; s.d = d
    try:
        for i in range(maxops):
            s.op()
            if i % 500 == 0: s.compress()
            if (s.d == -1 and not s.L) or (s.d == 1 and not s.R):
                k, ex = abstract(canon(s.L), canon(s.R), s.q, s.d, thr)
                if k in targets and i > 0: return ('ok', k, tuple(ex), s.steps)
    except Halted as h:
        return ('HALT', h.args[0][0])
    return ('LIMIT',)

if __name__ == '__main__':
    m = sys.argv[1]; key = sys.argv[2]
    rng = [tuple(map(int, r.split('-'))) for r in sys.argv[3].split(',')]
    maxops = int(sys.argv[4]) if len(sys.argv) > 4 else 2000000
    targets = set(sys.argv[5].split('|')) if len(sys.argv) > 5 else {key}
    for ex in itertools.product(*[range(a, b + 1) for a, b in rng]):
        r = step_family(m, key, ex, targets, maxops)
        print(ex, '->', r[0], *r[1:])
