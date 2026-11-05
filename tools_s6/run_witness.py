"""Strict halting-witness search over a machine list, for k in KS.
usage: run_witness.py MACHINES OUT KS"""
import sys, os, json, time
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from witness import search

def work(args):
    m, ks = args
    out = {}
    for k in ks:
        t0 = time.time()
        try:
            w = search(m, k, max_try=2000)
        except Exception as e:
            w = {'error': repr(e)[:100]}
        out[k] = w
        if w and 'halts_after' in w: break
    return m, out

if __name__ == '__main__':
    ms = [l.split()[-1] for l in open(sys.argv[1]) if l.strip()]
    ks = [int(x) for x in sys.argv[3].split(',')]
    with open(sys.argv[2], 'w') as f, Pool(1) as p:
        for m, out in p.imap_unordered(work, [(m, ks) for m in ms]):
            f.write(json.dumps({'machine': m, 'witness': {str(k): (None if v is None else {kk: (list(map(list, vv[2:4])) if kk == 'shape' and False else str(vv)) for kk, vv in v.items()}) for k, v in out.items()}}) + '\n'); f.flush()
