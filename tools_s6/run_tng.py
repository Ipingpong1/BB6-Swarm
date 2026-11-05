"""Run the TNG learner over a machine list.
usage: run_tng.py MACHINES_FILE OUT_PREFIX [NPROC] [SIM_STEPS]
writes OUT_PREFIX.claims (machine claim), OUT_PREFIX.jsonl (details), OUT_PREFIX.certs.jsonl (DFAs)"""
import sys, os, json, time
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tng import decide, collect_words

SCHEDULE1 = [(2, 1), (3, 1), (2, 2), (3, 2), (2, 3), (4, 2), (3, 3), (5, 2), (4, 3)]
SCHEDULE2 = [(6, 2, 1), (3, 4, 1), (4, 2, 4), (3, 3, 6), (6, 3, 1), (4, 3, 12), (4, 4, 1), (8, 3, 1)]
SCHEDULE = SCHEDULE1 if os.environ.get('TNG_PASS', '1') == '1' else SCHEDULE2

def work(args):
    m, sim_steps = args
    t0 = time.time()
    blind = sim_steps < 0          # soundness testing: learner sees only |sim_steps| steps
    words, halted = collect_words(m, abs(sim_steps), dense=abs(sim_steps), samples=1)
    if halted and not blind:
        return m, {'result': 'HALTS_IN_SIM'}, []
    log = []
    for sch in SCHEDULE:
        K, n = sch[0], sch[1]; M = sch[2] if len(sch) > 2 else 1
        if time.time() - t0 > float(os.environ.get('TNG_TL', '60')): break
        r = decide(m, K, n, words=words, max_iter=300, max_states=60000, M=M)
        log.append((K, n, r['result'], r.get('reason', ''), r.get('iter'), M))
        if r['result'] == 'NONHALT':
            r['K'] = K; r['n'] = n
            return m, r, log
    return m, {'result': 'FAIL'}, log

if __name__ == '__main__':
    path, out = sys.argv[1], sys.argv[2]
    nproc = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    sim_steps = int(sys.argv[4]) if len(sys.argv) > 4 else 20000
    ms = [l.split()[-1] for l in open(path) if l.strip()]
    fc = open(out + '.claims', 'w'); fj = open(out + '.jsonl', 'w'); fd = open(out + '.certs.jsonl', 'w')
    cnt = {}
    with Pool(nproc) as p:
        for m, r, log in p.imap_unordered(work, [(m, sim_steps) for m in ms]):
            claim = 'NONHALT' if r['result'] == 'NONHALT' else 'UNKNOWN'
            cnt[r['result']] = cnt.get(r['result'], 0) + 1
            fc.write(f'{m} {claim}\n'); fc.flush()
            fj.write(json.dumps({'machine': m, 'result': r['result'], 'K': r.get('K'), 'n': r.get('n'), 'log': log}) + '\n'); fj.flush()
            if claim == 'NONHALT':
                d = r['dfa']; d['machine'] = m
                fd.write(json.dumps(d) + '\n'); fd.flush()
    print(cnt)
