import sys, os
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sweep, signal
class TO(Exception): pass
def h(s, f): raise TO()
def work(a):
    mid, m = a
    signal.signal(signal.SIGALRM, h); signal.alarm(600)
    try:
        s = sweep.sweep(m, 200000, 8, 150000, maxkeys=8, samples=16, show=False, deep=True)
        nh = sum(len(r['halt']) for _, (n, r) in s.items()); nret = sum(r['ret'] for _, (n, r) in s.items())
        nlim = sum(r['lim'] for _, (n, r) in s.items())
        hk = [k for k, (n, r) in s.items() if r['halt']]
        return '%s\t%s\t%d\t%d\t%d\t%d\t%s' % (mid, m, len(s), nret, nh, nlim, ' | '.join(hk)[:300])
    except TO:
        return '%s\t%s\tTIMEOUT' % (mid, m)
    except Exception as e:
        return '%s\t%s\tERR %r' % (mid, m, e)
    finally:
        signal.alarm(0)
if __name__ == '__main__':
    lst = [l.split() for l in open(sys.argv[1]) if l.strip()]
    with Pool(int(sys.argv[2]) if len(sys.argv) > 2 else 2) as p:
        for r in p.imap_unordered(work, lst): print(r, flush=True)
