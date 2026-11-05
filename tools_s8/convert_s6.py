#!/usr/bin/env python3
"""convert_s6.py — convert an s6/s7 check_dfa.py certificate (DFA, head symbol (q,b) at the head cell)
into the s8 ctl_check.py NFA format (state letter written left of the head cell), adding 0-padding
closure (0* L 0*), which preserves closure and the represented configuration set.
Usage: python3 tools_s8/convert_s6.py s6cert.json > s8cert.json
"""
import sys, json

def convert(c):
    n = len(c['machine'].split('_')); N = c['nstates']; s0 = c['start']; F = set(c['accept']); d = c['delta']
    trans = []; nxt = N
    P = nxt; nxt += 1          # new start with 0-loop, behaves like s0
    Z = nxt; nxt += 1          # trailing 0* sink
    def add_from(src, row):
        nonlocal nxt
        for sym, t in enumerate(row):
            if sym < 2: trans.append([src, str(sym), t])
            else:
                q, b = divmod(sym - 2, 2)
                mid = nxt; nxt += 1
                trans.append([src, chr(65 + q), mid]); trans.append([mid, str(b), t])
    for s in range(N): add_from(s, d[s])
    add_from(P, d[s0]); trans.append([P, '0', P])
    accept = set(F) | {Z}
    if s0 in F: accept.add(P)
    for f in F: trans.append([f, '0', Z])
    trans.append([Z, '0', Z])
    return {"machine": c['machine'], "nfa": {"n": nxt, "start": [P], "accept": sorted(accept), "trans": trans},
            "converted_from": "s6 check_dfa format"}

if __name__ == '__main__':
    txt = open(sys.argv[1]).read().strip()
    certs = json.loads(txt) if txt.startswith('[') else [json.loads(l) for l in txt.split('\n') if l.strip()]
    for c in certs: print(json.dumps(convert(c)))
