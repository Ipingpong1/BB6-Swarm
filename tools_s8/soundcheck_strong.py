#!/usr/bin/env python3
"""soundcheck_strong.py — referee soundness check against analysis/soundset_strong.txt.

Usage:
  python3 tools_s8/soundcheck_strong.py <results-file> [--set analysis/soundset_strong.txt]

<results-file> is either
  * plain text lines  "<machine> <HALT|NONHALT|UNKNOWN> ..."   (PROBLEM.md smoke-test style), or
  * a results/*.jsonl file ({"machine":..., "claim": "HALT"|"NONHALT", ...}).

Every machine in the strong set HALTS (verified by direct simulation; step counts in the
set file).  Any NONHALT claim on one of them is a soundness VIOLATION.  A HALT claim is
only accepted if the reported step count (if any, 3rd token / "steps" field) matches.
Exit code 1 on any violation, 0 otherwise.

Machine strings are canonicalised before comparison: halting transitions written xyZ/xyH
become '---', trailing all-undefined states are dropped, so 5-state champions match their
6-state padded forms.
"""
import sys, json, re

def canon(m):
    m = m.strip()
    parts = m.split('_')
    out = []
    for p in parts:
        if len(p) != 6: return None
        a, b = p[:3], p[3:]
        a = '---' if (a == '---' or a[2] in 'ZH') else a
        b = '---' if (b == '---' or b[2] in 'ZH') else b
        out.append(a + b)
    while len(out) > 1 and out[-1] == '------': out.pop()
    return '_'.join(out)

def load_set(fn):
    d = {}
    for line in open(fn):
        line = line.strip()
        if not line or line.startswith('#'): continue
        t = line.split()
        c = canon(t[0])
        if c is None: continue
        steps = int(t[1]) if len(t) > 1 and t[1].isdigit() else None
        d[c] = steps
    return d

def main():
    args = sys.argv[1:]
    setfn = 'analysis/soundset_strong.txt'
    if '--set' in args:
        i = args.index('--set'); setfn = args[i+1]; del args[i:i+2]
    if not args:
        print(__doc__); sys.exit(2)
    strong = load_set(setfn)
    import os
    extra = os.path.join(os.path.dirname(setfn) or '.', 'soundset_strong_macro.txt')
    if setfn.endswith('soundset_strong.txt') and os.path.exists(extra): strong.update(load_set(extra))
    viol = 0; halt_ok = 0; halt_badsteps = 0; unknown = 0; seen = 0
    for line in open(args[0]):
        line = line.strip()
        if not line: continue
        m = claim = None; steps = None
        if line.startswith('{'):
            try: j = json.loads(line)
            except Exception: print('UNPARSEABLE', line[:80]); continue
            m = j.get('machine'); claim = str(j.get('claim','')).upper(); steps = j.get('steps')
        else:
            t = line.split()
            m = t[0]; claim = t[1].upper() if len(t) > 1 else ''
            if len(t) > 2 and t[2].isdigit(): steps = int(t[2])
        c = canon(m or '')
        if c is None or c not in strong: continue
        seen += 1
        true_steps = strong[c]
        if claim.startswith('NONHALT') or claim in ('INFINITE','LOOP','NON-HALT','NON_HALT'):
            viol += 1; print(f'VIOLATION  {m}  claimed {claim} but HALTS after {true_steps} steps')
        elif claim.startswith('HALT'):
            if steps is not None and true_steps is not None and int(steps) != true_steps:
                halt_badsteps += 1; print(f'STEPS-MISMATCH {m} reported {steps} true {true_steps}')
            else: halt_ok += 1
        else: unknown += 1
    print(f'strong-set machines seen: {seen}/{len(strong)}  HALT-ok: {halt_ok}  '
          f'HALT-bad-steps: {halt_badsteps}  UNKNOWN/other: {unknown}  VIOLATIONS: {viol}')
    sys.exit(1 if viol else 0)

if __name__ == '__main__': main()
