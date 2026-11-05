#!/usr/bin/env python3
"""pump_summary.py PUMP_OUTPUT MACHINES_TSV(S1, optional) -> markdown summary of pumping robustness."""
import sys, re, collections
fam = {}
if len(sys.argv) > 2:
    for l in open(sys.argv[2]):
        p = l.rstrip("\n").split("\t")
        if p[0] != "id":
            fam[p[0]] = p[2]
rows = []
for l in open(sys.argv[1]):
    t = l.split()
    if len(t) < 8 or t[2] != "runs":
        continue
    det = re.findall(r"\[run@(-?\d+) p(\d) e(\d+) ([+-]?-?\d+) halts@(\d+)\]", l)
    rows.append((t[0], t[1], int(t[3]), int(t[5]), int(t[7]), int(t[9]), det))
rob = [r for r in rows if r[4] == 0]
fra = [r for r in rows if r[4] > 0]
print("# Pumping robustness of the holdouts (s2-regular-languages)\n")
print("Configuration at T0 = 1e6 steps; each maximal run w^e (|w|<=4, e>=4) pumped to w^(e+p),")
print("p in {+-1,+-2,+-3,+-4,+-6,+-12,+60}; each pumped configuration simulated 1e6 steps.")
print("A halting pumped configuration is a concrete nearby halting configuration: any invariant /")
print("closed language containing it is not a certificate.  No halting pump within 1e6 steps does")
print("NOT mean robust forever.\n")
print("machines: %d, fragile (>=1 halting pump): %d, no halting pump: %d\n" % (len(rows), len(fra), len(rob)))
c = collections.Counter((fam.get(r[0], "?"), r[4] > 0) for r in rows)
print("| S1 family | fragile | no halting pump |\n|---|---|---|")
for f in sorted(set(k[0] for k in c)):
    print("| %s | %d | %d |" % (f, c[(f, True)], c[(f, False)]))
print("\n## Fragile machines (first halting pumps)\n")
print("| id | machine | runs | halting pumps / tried | fastest halt (steps) | examples: run offset from head, period, e, pump, halt step |")
print("|---|---|---|---|---|---|")
for r in sorted(fra, key=lambda r: r[5]):
    ex = "; ".join("%s p%s e%s %s @%s" % d for d in r[6][:3])
    print("| %s | %s | %d | %d/%d | %d | %s |" % (r[0], r[1], r[2], r[4], r[3], r[5], ex))
print("\n## Machines with no halting pump (ids)\n")
print(" ".join(sorted((r[0] for r in rob), key=int)))
