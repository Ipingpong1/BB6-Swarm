import sys, os
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import recur, signal
def work(a):
    mid, m = a
    try:
        ev, trans, rep, (ne, nr, nf) = recur.analyze(m, 600000, 3, show=False)
        shapes = len(set(k for k, _, _ in ev[len(ev)//2:]))
        late = len(set(k for k, _, _ in ev[-200:]))
        return '%s\t%s\t%d\t%d\t%d\t%d\t%d\t%d' % (mid, m, len(ev), shapes, late, ne, nr, nf)
    except Exception as e:
        return '%s\t%s\tERR %r' % (mid, m, e)
if __name__ == '__main__':
    lst = [l.split() for l in open(sys.argv[1]) if l.strip()]
    with Pool(4) as p:
        for r in p.imap_unordered(work, lst): print(r, flush=True)
