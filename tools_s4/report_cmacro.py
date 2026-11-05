"""Summarise cmacro batch outputs: id k off machine STATUS steps ..."""
import sys, collections, math
rows = []
for f in sys.argv[2:]:
    for l in open(f):
        p = l.split()
        if len(p) < 6: continue
        mid, k, off, m, st, steps = p[0], p[1], p[2], p[3], p[4], p[5]
        rows.append((mid, k, off, m, st, int(steps)))
out = open(sys.argv[1], 'w')
out.write('# cmacro pass (s4-acceleration): block-macro simulation with chain steps, no rules\n\n')
c = collections.Counter(r[4] for r in rows)
out.write('Machines: %d. Status: %s\n\n' % (len(rows), dict(c)))
if rows:
    ds = sorted(len(str(r[5])) for r in rows)
    out.write('Steps reached (decimal digits): min %d, median %d, max %d.\n\n' % (ds[0], ds[len(ds)//2], ds[-1]))
out.write('| id | machine | k | off | status | steps reached |\n|---|---|---|---|---|---|\n')
for r in sorted(rows, key=lambda r: int(r[0])):
    out.write('| %s | `%s` | %s | %s | %s | %.3e |\n' % (r[0], r[3], r[1], r[2], r[4], r[5]))
out.close()
