"""List bounded-shape holdouts where ASC never reached a feasible halting branch (only resource
limits) and/or no data-consistent halting witness was found: candidates for more compute or richer
invariant templates.  Reads results_s6_raw/summary_608.tsv (run summarize.py first)."""
import csv
rows = list(csv.DictReader(open('results_s6_raw/summary_608.tsv'), delimiter='\t'))
cand = []
for r in rows:
    if not r['ASC'].startswith('fail'): continue
    reasons = set(r['ASC'][5:].split(','))
    no_halt_branch = 'halting' not in reasons
    no_witness = r['witness'] in ('none-found',)
    if no_halt_branch or no_witness:
        cand.append((r['id'], r['machine'], r['s1_family'], r['min_shapes'], r['ASC'], r['witness']))
for c in sorted(cand, key=lambda x: int(x[3]) if x[3] else 10**9):
    print('\t'.join(c))
print(len(cand), 'candidates')
