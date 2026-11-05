#!/usr/bin/env python3
"""s3-counters: fastsim, print canonical tapes at edge events matching a regex (exponent tracking).
usage: track.py <machine> <maxops> <side L|R|LR> <regex> [maxprint] [every]"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fastsim import Sim, all_words, Halted, ctape
m = sys.argv[1]; n = int(sys.argv[2]); side = sys.argv[3]; rx = re.compile(sys.argv[4])
mp = int(sys.argv[5]) if len(sys.argv) > 5 else 100; every = int(sys.argv[6]) if len(sys.argv) > 6 else 1
s = Sim(m, all_words(2)); k = 0; seen = 0
try:
    for i in range(n):
        s.op()
        if i % 500 == 0: s.compress()
        if (s.d == -1 and not s.L and 'L' in side) or (s.d == 1 and not s.R and 'R' in side):
            t = ctape(s)
            if rx.search(t):
                seen += 1
                if seen % every == 0:
                    print('%16d  %s' % (s.steps, t[:300]), flush=True); k += 1
                    if k >= mp: break
except Halted as h: print('HALT', h)
print('steps', s.steps, 'ops', s.ops)
