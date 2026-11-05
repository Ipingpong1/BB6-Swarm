#!/usr/bin/env python3
"""s3-counters batch: autoshape+autoprove over a machine list; save certificates; verify each with a
separate ccheck.py process.  usage: batch.py <listfile id machine> <outtsv> [ops] [nshapes] [tlimit] [thr]"""
import sys, os, json, subprocess, time
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
CERTDIR = os.environ.get('CERTDIR', os.path.join(HERE, '..', 'results', 's3-certs'))

def work(args):
    mid, m, ops, ns, tl, thr = args
    import autoshape
    t0 = time.time()
    try:
        cert, msg, shapes = autoshape.attempt(m, ops, ns, tl, thr)
    except Exception as e:
        return (mid, m, 'ERROR', repr(e)[:200], time.time() - t0)
    if cert is None:
        return (mid, m, 'FAIL', msg.replace('\n', ' ')[:300], time.time() - t0)
    path = os.path.join(CERTDIR, '%s.json' % mid)
    json.dump(cert, open(path, 'w'), indent=1)
    r = subprocess.run([sys.executable, os.path.join(HERE, 'ccheck.py'), path], capture_output=True, text=True, timeout=600)
    ok = 'CERTIFICATE VALID' in r.stdout
    return (mid, m, 'CERT_VALID' if ok else 'CERT_INVALID', r.stdout.strip().splitlines()[-1][:300], time.time() - t0)

if __name__ == '__main__':
    lst = [l.split() for l in open(sys.argv[1]) if l.strip()]
    out = sys.argv[2]
    ops = int(sys.argv[3]) if len(sys.argv) > 3 else 300000
    ns = int(sys.argv[4]) if len(sys.argv) > 4 else 8
    tl = int(sys.argv[5]) if len(sys.argv) > 5 else 120
    thr = int(sys.argv[6]) if len(sys.argv) > 6 else 3
    with Pool(4) as p, open(out, 'w') as f:
        for r in p.imap_unordered(work, [(a, b, ops, ns, tl, thr) for a, b in lst]):
            f.write('\t'.join(str(x) for x in r) + '\n'); f.flush()
            print(r[0], r[2], r[3][:120], '%.0fs' % r[4], flush=True)
