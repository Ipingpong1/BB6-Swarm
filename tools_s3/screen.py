"""s3-counters: screen holdouts for fixed-shape tapes (few RLE tokens at edge events)."""
import sys, re, os, subprocess
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rle import compress, run

def shape(tok_str):
    return re.sub(r'\^(\d+)', lambda m: '^n' if int(m.group(1)) >= 3 else '^' + m.group(1), tok_str)

def analyze(args):
    mid, m, steps, start = args
    lines = run(m, steps, 1, start, 400)
    snaps = [l for l in lines if l and l[0].isdigit()]
    if not snaps: return (mid, m, None)
    shapes = {}; ntoks = []
    for l in snaps:
        p = l.split('\t'); hp = int(p[1]); t = p[3]
        s = compress(t[:hp]) + ' [' + p[2] + '] ' + compress(t[hp:])
        sh = shape(s); shapes[sh] = shapes.get(sh, 0) + 1
        ntoks.append(len(s.split()))
    last = snaps[-1].split('\t'); hp = int(last[1])
    return (mid, m, (len(snaps), len(shapes), max(ntoks), sum(ntoks) / len(ntoks), len(last[3]),
                     compress(last[3][:hp]) + ' [' + last[2] + '] ' + compress(last[3][hp:])))

if __name__ == '__main__':
    steps = int(sys.argv[2]); start = int(sys.argv[3])
    ms = [l.split() for l in open(sys.argv[1]) if l.strip()]
    with Pool(4) as p:
        res = p.map(analyze, [(a, b, steps, start) for a, b in ms])
    for mid, m, r in res:
        if r is None: print(mid, m, 'NOSNAP'); continue
        print('%s\t%s\t%d\t%d\t%d\t%.1f\t%d\t%s' % ((mid, m) + r))
