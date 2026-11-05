"""Per machine: pick block size/offset candidates by tape compression, race them briefly,
continue the best one. Output one JSON line per machine."""
import sys, json, time, math, traceback, accel
from multiprocessing import Pool

def digits(n):
    return len(str(n)) if n.bit_length() < 100000 else int(n.bit_length() * 0.30103) + 1

def summary(sim):
    st = sim.steps
    return dict(status=sim.status, steps_digits=digits(st), steps=str(st) if st < 10**30 else None,
                loops=sim.loops, rules=len(sim.rule_list), apps=sim.rule_apps, failed=sim.failed_proofs,
                maxlevel=max([r.level for r in sim.rule_list], default=0),
                nblocks=len(sim.left) + len(sim.right), tape=sim.tape_str(30)[:600])

def work(args):
    mid, tmstr, t_race, t_main = args
    t0 = time.time()
    try:
        tm = accel.parse_tm(tmstr)
        cands, st = accel.find_blocks(tm, 200000, 12, 4)
        cl = [(k, off) for k, off, sc in cands]
        if (1, 0) not in cl: cl.append((1, 0))
        race = []
        best = None
        for k, off in cl:
            sim = accel.sim_from_direct(tm, k, off, 20000)
            sim.run(time_limit=t_race)
            race.append((k, off, sim.status, digits(sim.steps)))
            if sim.status not in ('RUNNING',):
                best = (k, off, sim); break
            if best is None or sim.steps > best[2].steps:
                best = (k, off, sim)
        k, off, sim = best
        if sim.status == 'RUNNING':
            sim.run(time_limit=t_main)
        out = dict(id=mid, tm=tmstr, k=k, off=off, race=race, time=round(time.time() - t0, 1))
        out.update(summary(sim))
        if sim.status != 'RUNNING':
            out['rules_text'] = [r.describe(sim.mac) for r in sim.rule_list[:50]]
            import os
            cdir = os.environ.get('CERTDIR')
            if cdir:
                json.dump(accel.export_cert(sim, tmstr, k, off, 20000), open(os.path.join(cdir, '%s_%s.json' % (mid, sim.status)), 'w'))
        else:
            out['rules_text'] = [r.describe(sim.mac) for r in sorted(sim.rule_list, key=lambda r: -r.uses)[:8]]
        return out
    except Exception as e:
        return dict(id=mid, tm=tmstr, status='ERROR', err=traceback.format_exc()[-800:])

if __name__ == '__main__':
    infile, t_race, t_main, out = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
    sel = sys.argv[5] if len(sys.argv) > 5 else None
    ms = [l.split() for l in open(infile) if l.strip()]
    if sel:
        a, b = map(int, sel.split(':'))
        ms = ms[a:b]
    jobs = [(m[0], m[1], t_race, t_main) for m in ms]
    with Pool(4) as p, open(out, 'w') as f:
        for r in p.imap_unordered(work, jobs):
            f.write(json.dumps(r) + '\n'); f.flush()
            print(r['id'], r.get('k'), r.get('off'), r['status'], r.get('steps_digits'), r.get('rules'), r.get('maxlevel'), r.get('err', '')[-300:], flush=True)
