import sys, json, time, accel
from multiprocessing import Pool

def work(args):
    mid, tm, k, tl = args
    t0 = time.time()
    try:
        sim = accel.run_machine(tm, k, time_limit=tl)
        st = sim.steps
        return dict(id=mid, tm=tm, k=k, status=sim.status, steps_digits=len(str(st)), steps=st if st < 10**40 else None,
                    loops=sim.loops, rules=len(sim.rule_list), apps=sim.rule_apps, failed=sim.failed_proofs,
                    maxlevel=max([r.level for r in sim.rule_list], default=0),
                    nblocks=len(sim.left) + len(sim.right), time=round(time.time() - t0, 2),
                    tape=sim.tape_str(30)[:400])
    except Exception as e:
        return dict(id=mid, tm=tm, k=k, status='ERROR', err=repr(e)[:300])

if __name__ == '__main__':
    infile, ks, tl, out = sys.argv[1], [int(x) for x in sys.argv[2].split(',')], float(sys.argv[3]), sys.argv[4]
    lim = int(sys.argv[5]) if len(sys.argv) > 5 else None
    ms = [l.split() for l in open(infile) if l.strip()]
    if lim: ms = ms[:lim]
    jobs = [(m[0], m[1], k, tl) for m in ms for k in ks]
    with Pool(4) as p, open(out, 'w') as f:
        for r in p.imap_unordered(work, jobs):
            f.write(json.dumps(r) + '\n'); f.flush()
            if r['status'] not in ('RUNNING',):
                print(r['id'], r['k'], r['status'], r.get('steps_digits'), r.get('err', ''), flush=True)
