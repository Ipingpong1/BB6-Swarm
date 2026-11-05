import sys, os, io, contextlib, signal
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import onepar, sweep
class TO(Exception): pass
def h(s, f): raise TO()
def work(a):
    mid, m = a
    signal.signal(signal.SIGALRM, h); signal.alarm(500)
    buf = io.StringIO()
    try:
        keys = sweep.traj_keys(m, 300000, 1)
        one = sorted([k for k, v in keys.items() if len(v[0]) == 1], key=lambda k: -len(keys[k]))[:4]
        with contextlib.redirect_stdout(buf):
            orig = sweep.traj_keys
            onepar.traj_keys = lambda m, ops, thr: {k: keys[k] for k in one}
            onepar.onepar(m, 3, 30, 200000)
    except TO:
        buf.write('TIMEOUT\n')
    except Exception as e:
        buf.write('ERR %r\n' % e)
    finally:
        signal.alarm(0)
    return '##### %s %s\n%s' % (mid, m, buf.getvalue())
if __name__ == '__main__':
    lst = [l.split() for l in open(sys.argv[1]) if l.strip()]
    with Pool(2) as p:
        for r in p.imap_unordered(work, lst): print(r, flush=True)
