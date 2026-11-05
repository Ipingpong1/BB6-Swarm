"""s3-counters: list edge-event snapshots whose compressed form matches a regex; print exponents.
usage: events.py <machine> <maxsteps> <regex> [maxprint]"""
import sys, re, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rle import compress, run
if __name__ == '__main__':
    m = sys.argv[1]; ms = int(sys.argv[2]); rx = re.compile(sys.argv[3]); mp = int(sys.argv[4]) if len(sys.argv) > 4 else 10**9
    n = 0
    for l in run(m, ms, 1, 0, 10**8):
        p = l.split('\t')
        if len(p) < 4 or not p[0].isdigit(): print(l); continue
        hp = int(p[1]); t = p[3]
        s = compress(t[:hp]) + ' [' + p[2] + '] ' + compress(t[hp:])
        if rx.search(s):
            print('%14s  %s' % (p[0], s[:300])); n += 1
            if n >= mp: break
