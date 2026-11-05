"""Summarise deep-run JSONL into a markdown report (leads for other sessions)."""
import sys, json, collections
rs = [json.loads(l) for l in open(sys.argv[1])]
out = open(sys.argv[2], 'w')
hdr = sys.argv[3] if len(sys.argv) > 3 else 'Deep accelerated runs'
rs.sort(key=lambda r: -r.get('steps_digits', 0))
st = collections.Counter(r['status'] for r in rs)
out.write('# %s (s4-acceleration)\n\n' % hdr)
out.write('Machines: %d. Status counts: %s.\n\n' % (len(rs), dict(st)))
out.write('Any HALT here would come with a certificate in the session scratchpad, re-checkable with tools_s4/check_cert.py.\n')
out.write('`digits` = decimal digits of the exact number of simulated base steps reached (no halt).\n')
out.write('`GRules` = proven residue/affine macro maps (exact, valid for all values of the variables).\n\n')
import re
from fractions import Fraction
def ratios(r):
    out = set()
    for g in r.get('grules', []):
        # start blocks like ^(3*y12+7) and end blocks like ^(10*y12 + 31): ratio = 10/3
        starts = dict((v, int(m)) for m, v in re.findall(r'\^\((\d+)\*y(\d+)\+\d+\)', g.split('-->')[0]))
        for v in re.findall(r'\^\(y(\d+)\+\d+\)', g.split('-->')[0]):
            starts.setdefault(v, 1)
        end = g.split('-->')[1] if '-->' in g else ''
        for m, v in re.findall(r'(\d+)\*y(\d+)', end):
            if v in starts:
                out.add(str(Fraction(int(m), starts[v])))
    return ','.join(sorted(out, key=lambda s: float(Fraction(s))))
out.write('| id | machine | k | status | digits | loops | rules | max level | GRules | map ratios |\n|---|---|---|---|---|---|---|---|---|---|\n')
for r in rs:
    out.write('| %s | `%s` | %s | %s | %s | %s | %s | %s | %d | %s |\n' % (r['id'], r['tm'], r.get('k'), r['status'], r.get('steps_digits'),
              r.get('loops'), r.get('rules'), r.get('maxlevel'), len(r.get('grules', [])), ratios(r)))
out.write('\n## Proven macro maps (GRules) and dominant rules, per machine\n\n')
for r in rs:
    if not r.get('grules') and r.get('steps_digits', 0) < 30: continue
    out.write('### %s `%s` (k=%s, %s, 10^%s steps)\n\n' % (r['id'], r['tm'], r.get('k'), r['status'], r.get('steps_digits')))
    out.write('Final tape: `%s`\n\n' % r.get('tape', '')[:700])
    for g in r.get('grules', [])[:8]:
        out.write('- %s\n' % g[:700])
    for t in r.get('top_rules', [])[:4]:
        if t.startswith('GRule'): continue
        out.write('- %s\n' % t[:500])
    out.write('\n')
out.close()
