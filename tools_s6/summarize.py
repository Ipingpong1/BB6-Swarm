"""Build results_s6_raw/summary_608.tsv: one line per holdout with s1 family, TNG outcome,
ASC outcome, witness outcome.  Also prints aggregate tables."""
import json, os, sys, collections, glob, subprocess
R = 'results_s6_raw'
hold = [l.split() for l in open('holdout.txt') if l.strip()]
fam = {}
try:
    tsv = subprocess.run(['git', 'show', 'origin/swarm/s1-triage:analysis/machines.tsv'], capture_output=True, text=True).stdout
    for l in tsv.split('\n')[1:]:
        p = l.split('\t')
        if len(p) > 3: fam[p[1]] = p[2]
except Exception:
    pass
def load(pattern):
    d = {}
    for f in sorted(glob.glob(os.path.join(R, pattern))):
        for l in open(f):
            if l.strip():
                x = json.loads(l); d[x['machine']] = x
    return d
tng = load('tng_holdouts_part*.jsonl')
asc = load('asc_holdouts_part*.jsonl')
wit = load('witness_bounded*.jsonl')
shapes = {}
for l in open(os.path.join(R, 'shape_counts.txt')):
    p = l.split(' ', 2)
    best = min(int(t.split(':')[0]) for t in p[2].split() if ':' in t)
    shapes[p[1]] = best
rows = []; agg = collections.Counter(); fam_agg = collections.defaultdict(collections.Counter)
for idx, m in hold:
    t = tng.get(m)
    if t is None: tres = 'not-run'
    elif t['result'] == 'NONHALT': tres = 'CLOSED'
    else:
        reasons = collections.Counter(x[3] for x in t['log'])
        tres = 'fail:' + ','.join(f'{r.split()[0]}x{c}' for r, c in reasons.items())
    a = asc.get(m)
    if shapes.get(m, 10**9) >= 3000: ares = 'no-bounded-pattern(>=3000 shapes)'
    elif a is None: ares = 'not-run'
    elif a['result'] == 'NONHALT': ares = 'CLOSED'
    else:
        ares = 'fail:' + ','.join(sorted(set(str(x[2]).split()[0] for x in a['log'] if x[0] != 'check')))
    w = wit.get(m)
    if w is None: wres = '-'
    else:
        found = [(k, v) for k, v in w['witness'].items() if v and 'halts_after' in v]
        wres = f'witness(k={found[0][0]},halts={found[0][1]["halts_after"]})' if found else 'none-found'
    f = fam.get(m, '?')
    rows.append((idx, m, f, shapes.get(m, ''), tres, ares, wres))
    agg[('TNG', tres.split(':')[0])] += 1; agg[('ASC', ares.split(':')[0].split('(')[0])] += 1
    fam_agg[f.split('-')[0]][('ASC', ares.split(':')[0].split('(')[0])] += 1
with open(os.path.join(R, 'summary_608.tsv'), 'w') as fo:
    fo.write('id\tmachine\ts1_family\tmin_shapes\tTNG\tASC\twitness\n')
    for r in rows: fo.write('\t'.join(map(str, r)) + '\n')
for k, v in sorted(agg.items()): print(k, v)
