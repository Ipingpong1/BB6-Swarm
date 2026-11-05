"""s3-counters: print edge-event snapshots only where the abstract shape changes (regime transitions).
usage: macro.py <machine> <maxsteps> [side L|R|B] [mink]"""
import sys, re, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rle import compress, run

def shape(s): return re.sub(r'\^(\d+)', lambda m: '^n' if int(m.group(1)) >= 3 else '^' + m.group(1), s)

if __name__ == '__main__':
    m = sys.argv[1]; ms = int(sys.argv[2]); side = sys.argv[3] if len(sys.argv) > 3 else 'B'
    lines = run(m, ms, 1, 0, 10**7)
    prev = None; prevline = None; cnt = 0
    for l in lines:
        p = l.split('\t')
        if len(p) < 4 or not p[0].isdigit(): print(l); continue
        hp = int(p[1]); t = p[3]
        if side == 'L' and hp != 0: continue
        if side == 'R' and hp != len(t) - 1: continue
        s = compress(t[:hp]) + ' [' + p[2] + '] ' + compress(t[hp:])
        sh = shape(s)
        if sh != prev:
            if prevline and cnt > 1: print('   ... x%d  last: %s' % (cnt, prevline))
            print('%12s  %s' % (p[0], s)); cnt = 0
        cnt += 1; prev = sh; prevline = '%s  %s' % (p[0], s)
    if prevline: print('   ... x%d  last: %s' % (cnt, prevline))
