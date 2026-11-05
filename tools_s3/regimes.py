#!/usr/bin/env python3
"""s3-counters: print regime changes using fastsim (edge events only, shape = tape with big exponents abstracted)."""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fastsim import Sim, all_words, Halted, ctape

def shape_of(s, thr=3):
    return re.sub(r'\^(\d+)', lambda m: '^n' if int(m.group(1)) >= thr else '^' + m.group(1), s)

def regimes(m, maxops, wl=2, maxprint=200, side='LR', thr=3, width=250):
    s = Sim(m, all_words(wl)); prev = None; cnt = 0; last = None; printed = 0
    try:
        for i in range(maxops):
            s.op()
            if i % 500 == 0: s.compress()
            edge = (s.d == -1 and not s.L and 'L' in side) or (s.d == 1 and not s.R and 'R' in side)
            if edge:
                t = ctape(s); sh = shape_of(t, thr)
                if sh != prev:
                    if last and cnt > 1: print('      ... x%d  last %s' % (cnt, last[:width]))
                    print('%14d  %s' % (s.steps, t[:width])); printed += 1; cnt = 0
                    if printed >= maxprint: return
                prev = sh; cnt += 1; last = '%d  %s' % (s.steps, t)
    except Halted as h: print('HALT', h)
    if last: print('      ... x%d  last %s' % (cnt, last[:width]))
    print('steps', s.steps)

if __name__ == '__main__':
    m = sys.argv[1]; n = int(sys.argv[2]); wl = int(sys.argv[3]) if len(sys.argv) > 3 else 2
    side = sys.argv[4] if len(sys.argv) > 4 else 'LR'
    regimes(m, n, wl, side=side)
