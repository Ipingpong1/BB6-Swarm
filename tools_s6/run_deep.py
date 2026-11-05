"""Deep accelerated simulation of every machine in a list (auto block size by acceleration ratio).
usage: run_deep.py MACHINES OUT MAX_MACRO"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from deep_sim import deep, best_k
ms = [l.split() for l in open(sys.argv[1]) if l.strip()]
mx = int(sys.argv[3])
with open(sys.argv[2], 'w') as f:
    for p in ms:
        m = p[-1]; t0 = time.time()
        k, ratio = best_k(m, ks=(1, 2, 3, 4, 6, 8, 12, 16, 24, 32), probe=50000)
        res, it, base, info = deep(m, k, mx)
        f.write(json.dumps({'id': p[0], 'machine': m, 'k': k, 'result': res, 'macro': it, 'base_steps': base,
                            'secs': round(time.time() - t0, 1)}) + '\n'); f.flush()
