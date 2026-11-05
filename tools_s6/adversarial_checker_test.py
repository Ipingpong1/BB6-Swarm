"""Adversarial soundness test for check_dfa.py: for every passing certificate (M, D), check D against
every single-transition mutant M' of M that provably halts (direct simulation) -> must FAIL."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_dfa
from mutants import mutants
from soundset import fast_halt_steps

certs = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
lim = int(sys.argv[2]) if len(sys.argv) > 2 else 100000
tested = 0; viol = 0
for c in certs:
    ok, _ = check_dfa.check(c)
    if not ok: continue
    ms = mutants(c['machine'])
    res = fast_halt_steps(ms, lim)
    for m2 in ms:
        if res[m2] == -1: continue
        c2 = dict(c); c2['machine'] = m2
        ok2, msg = check_dfa.check(c2)
        tested += 1
        if ok2:
            viol += 1; print('VIOLATION', m2, 'halts at', res[m2], 'but DFA accepted')
print(f'{len(certs)} certificates, {tested} (halting mutant, DFA) pairs tested, violations: {viol}')
