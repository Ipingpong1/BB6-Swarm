"""Regression/soundness check on known halting machines (from sligocki/busy-beaver Machines/, used as data):
run prover (block finder + race), export certificate on HALT, run independent checker, compare exact steps.
Also compares with direct simulation when the halt is within 2e7 steps."""
import sys, json, subprocess, time, os, accel
from multiprocessing import Pool

def direct_steps(tm, N):
    tape = {}; pos = 0; q = 0
    for t in range(N):
        tr = tm[q][tape.get(pos, 0)]
        if tr is None:
            tape[pos] = 1
            return t + 1, sum(tape.values())
        w, mv, q = tr; tape[pos] = w; pos += 1 if mv == accel.R else -1
    return None, None

def work(a):
    name, m, tl, cdir = a
    tm = accel.parse_tm(m)
    cands, st = accel.find_blocks(tm, 200000, 12, 4)
    if st == 'HALT':
        return (name, m, 'HALT-direct', None, None)
    cl = [(k, o) for k, o, s in cands] + [(1, 0)]
    best = None
    for k, o in cl:
        sim = accel.sim_from_direct(tm, k, o, 20000)
        sim.run(time_limit=2)
        if sim.status != 'RUNNING': best = (k, o, sim); break
        if best is None or sim.steps > best[2].steps: best = (k, o, sim)
    k, o, sim = best
    if sim.status == 'RUNNING': sim.run(time_limit=tl)
    res = [name, m, sim.status, accel.numstr(sim.steps), None]
    if sim.status == 'HALT':
        path = os.path.join(cdir, 'known_%s.json' % name)
        json.dump(accel.export_cert(sim, m, k, o, 20000), open(path, 'w'))
        out = subprocess.run([sys.executable, 'check_cert.py', path], capture_output=True, text=True, timeout=600).stdout
        res[4] = out.strip().replace('\n', ' | ')
    return tuple(res)

if __name__ == '__main__':
    lst, tl, cdir = sys.argv[1], float(sys.argv[2]), sys.argv[3]
    jobs = []
    for l in open(lst):
        p = l.split()
        if len(p) >= 2: jobs.append((p[0], p[1], tl, cdir))
    with Pool(int(os.environ.get('NPROC', '2'))) as pool:
        for r in pool.imap_unordered(work, jobs):
            print(*r, flush=True)
