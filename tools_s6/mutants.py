"""Strong soundness set: single-transition mutants of holdouts that HALT late.
Each holdout entry (incl. its '---') is replaced by every alternative (write,move,next) or '---';
mutants with exactly one '---' (or more) that halt from blank tape between MIN and LIMIT steps
are kept.  These look like holdouts (same structure) but halt -> good false-NONHALT bait.
usage: python3 tools_s6/mutants.py OUT MIN LIMIT [MAXPER]
"""
import sys, os, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tmlib import load_holdouts
from soundset import fast_halt_steps

def mutants(m):
    parts = m.split('_'); n = len(parts)
    out = []
    for s in range(n):
        for b in range(2):
            cur = parts[s][3*b:3*b+3]
            alts = ['---'] + [f'{w}{d}{chr(65+x)}' for w in '01' for d in 'LR' for x in range(n)]
            for a in alts:
                if a == cur: continue
                np_ = list(parts)
                np_[s] = parts[s][:3*b] + a + parts[s][3*b+3:]
                mm = '_'.join(np_)
                if '---' in mm:
                    out.append(mm)
    return out

if __name__ == '__main__':
    out, lo, lim = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    maxper = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    rng = random.Random(7)
    keep = []
    for idx, m in load_holdouts():
        ms = mutants(m)
        res = fast_halt_steps(ms, lim)
        good = [(x, res[x]) for x in ms if res[x] != -1 and res[x] >= lo]
        rng.shuffle(good)
        keep.extend(good[:maxper])
    with open(out, 'w') as f:
        for x, h in keep:
            f.write(x + '\n')
    hs = sorted(h for _, h in keep)
    print(f'{len(keep)} mutants; halt step min {hs[0]} median {hs[len(hs)//2]} max {hs[-1]}')
