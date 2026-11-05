"""Run ASC over a machine list; every NONHALT is re-verified by the independent check_asc.py.
usage: run_asc.py MACHINES OUT_PREFIX [NPROC] [KS] [TIME_PER_K] [BLIND_MACRO]"""
import sys, os, json, time
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import asc, check_asc

def work(args):
    m, ks, tl, blind = args
    log = []
    for k in ks:
        t0 = time.time()
        try:
            r = asc.prove(m, k, time_limit=tl, max_macro=(blind if blind else int(os.environ.get('ASC_MAX_MACRO', '100000'))), ignore_halt=bool(blind),
                          max_nodes=int(os.environ.get('ASC_MAX_NODES', '3000')), node_factor=int(os.environ.get('ASC_NODE_FACTOR', '3')))
        except Exception as e:
            r = {'result': 'ERROR', 'reason': repr(e)[:200]}
        log.append((k, r['result'], r.get('reason', ''), r.get('nodes'), round(time.time() - t0, 1)))
        if r['result'] == 'HALTS_IN_SIM':
            return m, 'HALT_SIM', log, None
        if r['result'] == 'NONHALT':
            cert = {'machine': m, 'k': k, 'cert': r['cert'], 'mod': r.get('mod')}
            ok, msg = check_asc.check(cert)
            log.append(('check', ok, msg))
            if ok:
                return m, 'NONHALT', log, cert
            return m, 'CHECKER_REJECTED', log, cert
    return m, 'UNKNOWN', log, None

if __name__ == '__main__':
    path, out = sys.argv[1], sys.argv[2]
    nproc = int(sys.argv[3]) if len(sys.argv) > 3 else 2
    ks = [int(x) for x in sys.argv[4].split(',')] if len(sys.argv) > 4 else [1, 2, 3]
    tl = float(sys.argv[5]) if len(sys.argv) > 5 else 60
    blind = int(sys.argv[6]) if len(sys.argv) > 6 else 0
    ms = []; perks = {}
    for l in open(path):
        p_ = l.split()
        if not p_: continue
        if len(p_) >= 3 and ',' in p_[-1] or (len(p_) >= 3 and p_[-1].isdigit()):
            perks[p_[1]] = [int(x) for x in p_[-1].split(',')]; ms.append(p_[1])
        else:
            ms.append(p_[-1])
    fc = open(out + '.claims', 'w'); fj = open(out + '.jsonl', 'w'); fd = open(out + '.certs.jsonl', 'w')
    cnt = {}
    with Pool(nproc) as p:
        for m, res, log, cert in p.imap_unordered(work, [(m, perks.get(m, ks), tl, blind) for m in ms]):
            cnt[res] = cnt.get(res, 0) + 1
            fc.write(f'{m} {"NONHALT" if res == "NONHALT" else "UNKNOWN"}\n'); fc.flush()
            fj.write(json.dumps({'machine': m, 'result': res, 'log': log}) + '\n'); fj.flush()
            if cert is not None and res == 'NONHALT':
                fd.write(json.dumps(cert) + '\n'); fd.flush()
    print(cnt)
