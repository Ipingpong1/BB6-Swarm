"""s3-counters: run-length compression of tape snapshots into blocks w^k (heuristic, display only)."""
import sys, subprocess, os
HERE = os.path.dirname(os.path.abspath(__file__))

def compress(s, maxw=8, mink=3):
    out = []; i = 0; n = len(s); lit = ''
    while i < n:
        best = None
        for L in range(1, maxw + 1):
            w = s[i:i + L]
            if len(w) < L: break
            k = 1
            while s[i + k * L:i + (k + 1) * L] == w: k += 1
            cov = k * L
            if k >= mink and (best is None or cov > best[0] + L - 1 if best else True):
                if best is None or cov > best[0]: best = (cov, w, k)
        if best and best[2] >= mink:
            if lit: out.append(lit); lit = ''
            out.append('(%s)^%d' % (best[1], best[2]) if len(best[1]) > 1 else '%s^%d' % (best[1], best[2]))
            i += best[0]
        else:
            lit += s[i]; i += 1
    if lit: out.append(lit)
    return ' '.join(out)

def show(line):
    p = line.rstrip('\n').split('\t')
    if len(p) < 4: return line.rstrip()
    step, hp, st, t = int(p[0]), int(p[1]), p[2], p[3]
    left, right = t[:hp], t[hp:]
    return '%12d %s  %s  [%s]  %s' % (step, len(t), compress(left), st, compress(right))

def run(machine, maxsteps, mode, arg='0', maxsnap=100000):
    r = subprocess.run([os.path.join(HERE, 'tmsim'), machine, str(maxsteps), str(mode), str(arg), str(maxsnap)],
                       capture_output=True, text=True)
    return r.stdout.splitlines()

if __name__ == '__main__':
    m = sys.argv[1]; ms = int(sys.argv[2]); mode = int(sys.argv[3]); arg = sys.argv[4] if len(sys.argv) > 4 else '0'
    every = int(sys.argv[5]) if len(sys.argv) > 5 else 1
    lines = run(m, ms, mode, arg)
    for j, l in enumerate(lines):
        if j % every == 0 or j == len(lines) - 1: print(show(l))
