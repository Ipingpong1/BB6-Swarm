#!/usr/bin/env python3
"""s3-counters: macro-family census.  For each machine: one-parameter edge-event families on its trajectory
(fastsim), each tabulated with cfammap for N=3..NMAX; classify:
  OVERFLOW c   : halting set nonempty and = {2^k - c} subset (overflow-type, Cryptid-like)
  HALTSET      : halting instances, irregular set (Collatz-like halting branch)
  NOHALT       : no halting instance in any family (candidate for a total map)
  NOFAMILY     : no one-parameter family on the trajectory
usage: census.py <list id machine> <out.tsv> [nproc]"""
import sys, os, subprocess, signal
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
NMAX = 120; MAXS = 20000000

def fams(m):
    from sweep import traj_keys
    keys = traj_keys(m, 300000, 1)
    one = [k for k, v in keys.items() if len(v[0]) == 1 and len(v) >= 3]
    return sorted(one, key=lambda k: -len(keys[k]))[:4], {k: len(keys[k]) for k in one}

def tab(m, key):
    r = subprocess.run([os.path.join(HERE, 'cfammap'), m, key, '3', str(NMAX), str(MAXS)],
                       capture_output=True, text=True, timeout=1800)
    data = {}; halts = []; lim = 0
    for l in r.stdout.splitlines():
        p = l.split()
        if len(p) >= 3 and p[1] == '->': data[int(p[0])] = int(p[2])
        elif len(p) >= 2 and p[1] == 'HALT': halts.append(int(p[0]))
        else: lim += 1
    return data, halts, lim

def overflow_c(halts):
    for c in range(-8, 9):
        if halts and all(h + c > 0 and ((h + c) & (h + c - 1)) == 0 for h in halts): return c
    return None

def work(a):
    mid, m = a
    try:
        ks, cnt = fams(m)
        if not ks: return '%s\t%s\tNOFAMILY\t\t' % (mid, m)
        parts = []; verdict = 'NOHALT'
        for k in ks:
            data, halts, lim = tab(m, k)
            c = overflow_c(halts)
            if halts:
                v = 'OVERFLOW c=%d' % c if c is not None and len(halts) >= 3 else 'HALTSET'
                if verdict == 'NOHALT' or (verdict == 'HALTSET' and v.startswith('OVERFLOW')): verdict = v
            parts.append('%s [seen %d, ok %d, halt %s, limit %d]' % (k, cnt[k], len(data), halts[:10], lim))
        return '%s\t%s\t%s\t%s' % (mid, m, verdict, ' | '.join(parts))
    except Exception as e:
        return '%s\t%s\tERROR %r\t' % (mid, m, e)

if __name__ == '__main__':
    lst = [l.split()[:2] for l in open(sys.argv[1]) if l.strip()]
    done = set()
    if os.path.exists(sys.argv[2]):
        done = {l.split('\t')[0] for l in open(sys.argv[2])}
    lst = [x for x in lst if x[0] not in done]
    with Pool(int(sys.argv[3]) if len(sys.argv) > 3 else 2) as p, open(sys.argv[2], 'a') as f:
        for r in p.imap_unordered(work, lst):
            f.write(r + '\n'); f.flush()
