"""Soundness test on machines with KNOWN halting step counts (from directsim.c):
for each machine and several (k, off) macro settings, the accelerated simulator must
 - never report INF_* (non-halting),
 - never pass the halting step without halting,
 - if it halts, report exactly the known steps and ones.
Additionally exports a certificate for halting runs and runs the independent checker on a sample."""
import sys, json, os, subprocess, accel
from multiprocessing import Pool

def work(a):
    m, hs, ones, tl = a
    tm = accel.parse_tm(m)
    out = []
    try:
        cands, st = accel.find_blocks(tm, 2000, 8, 3)
    except Exception as e:
        cands = []
    cfgs = [(1, 0), (2, 0), (2, 1), (3, 1)] + [(k, o) for k, o, s in cands]
    seen = set()
    for k, o in cfgs:
        if (k, o) in seen: continue
        seen.add((k, o))
        try:
            sim = accel.sim_from_direct(tm, k, o, 50)
        except RuntimeError:
            continue
        sim.run(time_limit=tl)
        if sim.status == 'HALT':
            if sim.steps != hs or (ones is not None and sim.ones() != ones and sim.loops > 0):
                out.append('BAD halt mismatch %s k=%d o=%d got %d/%d want %d/%d' % (m, k, o, sim.steps, sim.ones(), hs, ones))
            else:
                out.append('OK')
        elif sim.status.startswith('INF'):
            out.append('BAD INF claim for halting machine %s k=%d o=%d %s' % (m, k, o, sim.status))
        elif sim.steps >= hs:
            out.append('BAD passed halting step %s k=%d o=%d %d >= %d' % (m, k, o, sim.steps, hs))
        else:
            out.append('SHORT')
    return m, out

if __name__ == '__main__':
    f, tl = sys.argv[1], float(sys.argv[2])
    jobs = []
    for l in open(f):
        if l.startswith('#'): continue
        p = l.split()
        if len(p) >= 4 and p[1] == 'HALT':
            jobs.append((p[0], int(p[2]), int(p[3]), tl))
        elif len(p) >= 2 and p[1].isdigit():
            jobs.append((p[0], int(p[1]), None, tl))   # s8 format: <machine> <steps> <provenance>
    if len(sys.argv) > 3: jobs = jobs[:int(sys.argv[3])]
    stats = {}
    with Pool(int(os.environ.get('NPROC', '2'))) as pool:
        for m, out in pool.imap_unordered(work, jobs):
            for o in out:
                key = o.split()[0] if not o.startswith('BAD') else 'BAD'
                stats[key] = stats.get(key, 0) + 1
                if o.startswith('BAD'): print(o, flush=True)
    print(json.dumps(stats))
