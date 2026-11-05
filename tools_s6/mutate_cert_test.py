"""Sensitivity test for check_asc.py and cert_sim_check.py: corrupt valid ASC certificates and count
rejections.  Corruptions: (a) delete a random non-start node that the run visits, (b) tighten a random
constraint by 1, (c) delete one residue from a residue set.  A corruption may leave a still-valid
certificate (e.g. tightening a slack constraint), so rejection rates < 100% are expected for (b)/(c)."""
import json, random, sys, copy, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_asc, cert_sim_check
rng = random.Random(4)
certs = [json.loads(l) for l in open(sys.argv[1]) if l.strip()][:int(sys.argv[2]) if len(sys.argv) > 2 else 25]
stats = {}
for c in certs:
    for kind in ('del_node', 'tighten', 'drop_residue'):
        c2 = copy.deepcopy(c); nodes = c2['cert']
        if kind == 'del_node':
            if len(nodes) < 2: continue
            del nodes[rng.randrange(1, len(nodes))]
        elif kind == 'tighten':
            cand = [(i, j) for i, nd in enumerate(nodes) for j in range(len(nd['inv']))]
            if not cand: continue
            i, j = rng.choice(cand); nodes[i]['inv'][j][1] -= 1
        else:
            cand = [(i, v) for i, nd in enumerate(nodes) for v, rs in (nd['res'] or {}).items() if len(rs) > 1]
            if not cand: continue
            i, v = rng.choice(cand); nodes[i]['res'][v] = nodes[i]['res'][v][1:]
        ok1, _ = check_asc.check(c2)
        ok2, _ = cert_sim_check.check(c2, 2000)
        st = stats.setdefault(kind, [0, 0, 0, 0])
        st[0] += 1; st[1] += (not ok1); st[2] += (not ok2); st[3] += (ok1 and not ok2)
for k, (n, r1, r2, bad) in stats.items():
    print(f'{k}: {n} corrupted certs; check_asc rejected {r1}; sim-guard rejected {r2}; '
          f'ACCEPTED by check_asc but caught by simulation: {bad}')
