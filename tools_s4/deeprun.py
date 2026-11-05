"""Deep accelerated runs for selected machines (given k, off). Writes JSON summary per machine,
exports certificate if the run stops (HALT / INF_*). Records a coarse time series of
(loops, log10 steps, number of blocks, number of 'small' blocks (count < 1000), sum of small counts)."""
import sys, json, time, os, accel
from multiprocessing import Pool

def digits(n):
    return int(n.bit_length() * 0.30103) + 1 if n > 0 else 0

def work(args):
    mid, tmstr, k, off, tl, certdir = args
    t0 = time.process_time()
    try:
        tm = accel.parse_tm(tmstr)
        sim = accel.sim_from_direct(tm, k, off, 20000)
        series = []
        chunk = 10.0
        while time.process_time() - t0 < tl and sim.status == 'RUNNING':
            sim.run(time_limit=min(chunk, tl - (time.process_time() - t0)))
            blocks = sim.left[1:] + sim.right[1:]
            small = [b[1] for b in blocks if b[1] < 1000]
            series.append((round(time.process_time() - t0), sim.loops, digits(sim.steps), len(blocks), len(small), sum(small)))
        out = dict(id=mid, tm=tmstr, k=k, off=off, status=sim.status, steps_digits=digits(sim.steps),
                   loops=sim.loops, rules=len(sim.rule_list), maxlevel=max([r.level for r in sim.rule_list], default=0),
                   series=series, tape=sim.tape_str(40)[:1500], time=round(time.process_time() - t0))
        out['top_rules'] = [r.describe(sim.mac)[:600] + ' uses %d' % r.uses for r in sorted(sim.rule_list, key=lambda r: -r.uses)[:10]]
        out['grules'] = [r.describe(sim.mac)[:800] + ' uses %d' % r.uses for r in sim.rule_list if getattr(r, 'general', False)]
        if sim.status != 'RUNNING':
            json.dump(accel.export_cert(sim, tmstr, k, off, 20000), open(os.path.join(certdir, '%s_%s.json' % (mid, sim.status)), 'w'))
            out['rules_text'] = [r.describe(sim.mac) for r in sim.rule_list[:60]]
        return out
    except Exception as e:
        import traceback
        return dict(id=mid, tm=tmstr, status='ERROR', err=traceback.format_exc()[-600:])

if __name__ == '__main__':
    sel, tl, out, certdir = sys.argv[1], float(sys.argv[2]), sys.argv[3], sys.argv[4]
    jobs = []
    for l in open(sel):
        mid, tmstr, k, off = l.split()[:4]
        jobs.append((mid, tmstr, int(k), int(off), tl, certdir))
    nproc = int(os.environ.get('NPROC', '4'))
    with Pool(nproc) as p, open(out, 'w') as f:
        for r in p.imap_unordered(work, jobs):
            f.write(json.dumps(r) + '\n'); f.flush()
            print(r['id'], r['status'], r.get('steps_digits'), r.get('err', '')[-200:], flush=True)
