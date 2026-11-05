#!/usr/bin/env python3
"""s3-counters: accelerated halting search with fastsim (exact; chain steps over whole blocks).
Reports HALT with the exact step count, otherwise the number of TM steps reached.
usage: halt_search.py <list id machine> <ops> [nproc]"""
import sys, os, time
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fastsim import Sim, all_words, Halted
OPS = 0
def work(a):
    mid, m = a; t0 = time.time()
    s = Sim(m, all_words(2))
    try:
        for i in range(OPS):
            s.op()
            if i % 1000 == 0: s.compress()
    except Halted as h:
        return '%s\t%s\tHALT\t%d\t%s%d\t%.0fs' % (mid, m, h.args[0][0], h.args[0][1], h.args[0][2], time.time() - t0)
    return '%s\t%s\tRUN\t%d\t-\t%.0fs' % (mid, m, s.steps, time.time() - t0)
if __name__ == '__main__':
    lst = [l.split()[:2] for l in open(sys.argv[1]) if l.strip()]
    OPS = int(sys.argv[2]); n = int(sys.argv[3]) if len(sys.argv) > 3 else 2
    with Pool(n, initializer=globals().update, initargs=({'OPS': OPS},)) as p:
        for r in p.imap_unordered(work, lst): print(r, flush=True)
