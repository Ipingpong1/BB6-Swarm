#!/usr/bin/env python3
"""build_soundset.py — assemble analysis/soundset_strong.txt from raw candidate files.

Usage: python3 tools_s8/build_soundset.py OUT MINSTEPS CAP file1 [file2 ...]
Each input line: "<machine> [<steps>] [<source>]" (extra tokens ignored). Machines are
canonicalised to 6-state bbchallenge form (halting transitions -> '---', padded with '------'),
deduplicated, and EVERY machine is re-simulated with tools_s8/bbsim (cap CAP). Only machines
that halt with steps >= MINSTEPS are written. Output line: "<machine> <steps> <source>".
Exits non-zero if any input machine that claimed a step count disagrees with the simulator.
"""
import sys, subprocess, os, tempfile, collections

def canon6(m):
    parts = m.strip().split('_')
    out = []
    for p in parts:
        if len(p) != 6: return None
        a, b = p[:3], p[3:]
        a = '---' if (a == '---' or a[2] in 'ZH') else a
        b = '---' if (b == '---' or b[2] in 'ZH') else b
        out.append(a + b)
    if len(out) > 6: return None
    while len(out) < 6: out.append('------')
    return '_'.join(out)

def main():
    out, minsteps, cap = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    files = sys.argv[4:]
    cand = collections.OrderedDict()
    for fn in files:
        for line in open(fn):
            t = line.split()
            if not t or t[0].startswith('#'): continue
            c = canon6(t[0])
            if c is None: continue
            claimed = int(t[1]) if len(t) > 1 and t[1].isdigit() else None
            src = t[2] if len(t) > 2 else os.path.basename(fn)
            if c not in cand: cand[c] = (claimed, src)
    tmp = tempfile.NamedTemporaryFile('w', delete=False, suffix='.txt')
    for c in cand: tmp.write(c + '\n')
    tmp.close()
    res = subprocess.run(['tools_s8/bbsim', 'batch', tmp.name, str(cap)], capture_output=True, text=True).stdout
    rows = []; bad = 0; nonhalt = 0; short = 0; best = {}
    for line in res.splitlines():
        t = line.split()
        m, status = t[0], t[1]
        claimed, src = cand[m]
        if status != 'HALT':
            nonhalt += 1
            if claimed is not None and claimed <= cap:
                bad += 1; print('DISAGREE (claimed halt, sim did not):', m, claimed, src)
            continue
        steps = int(t[2])
        if claimed is not None and claimed != steps:
            bad += 1; print('DISAGREE (step count):', m, 'claimed', claimed, 'sim', steps, src)
        if steps < minsteps: short += 1; continue
        # behavioural dedup: key = trace-minimal machine (unused transitions -> '---').
        # keep the representative with the FEWEST '---' (looks most like a holdout).
        key = [x for x in t if x.startswith('minimal=')][0][8:]
        score = (m.count('---'), m)
        if key not in best or score < best[key][0]:
            best[key] = (score, steps, m, src)
    dups = 0
    for key, (score, steps, m, src) in best.items():
        rows.append((steps, m, src))
    rows.sort()
    with open(out, 'w') as f:
        f.write('# analysis/soundset_strong.txt — s8-referee strong soundness set.\n')
        f.write('# Every machine below HALTS; steps verified by direct simulation (tools_s8/bbsim).\n')
        f.write('# Format: <machine (6-state, --- = undefined/halt)> <halting step> <provenance>\n')
        f.write('# Step convention: the halting transition counts as a step (BB(5) champion = 47176870).\n')
        f.write('# A decider that outputs NONHALT for ANY of these is unsound. Check with\n')
        f.write('#   python3 tools_s8/soundcheck_strong.py <your results file>\n')
        for steps, m, src in rows: f.write(f'{m} {steps} {src}\n')
    hist = collections.Counter(len(str(s)) - 1 for s, _, _ in rows)
    print(f'wrote {len(rows)} behaviourally-distinct machines to {out}; dropped {short} short, {nonhalt} not halting within cap; '
          f'disagreements={bad}; log10 histogram: {dict(sorted(hist.items()))}')
    sys.exit(1 if bad else 0)

if __name__ == '__main__': main()
