#!/usr/bin/env python3
"""INDEPENDENT checker for 'closed regular language' NONHALT certificates (s6/s7 sessions).

Deliberately self-contained: does not import any other s6/s7 code.

Certificate (JSON): {"machine": "<bbchallenge text>", "nstates": N, "start": s0,
                     "accept": [states], "delta": [[next state for each symbol] for each state]}
Symbol order: index 0 = tape symbol 0, 1 = tape symbol 1, 2+2q+b = head in state q reading b
(q = 0 for A, 1 for B, ...).

Semantics.  A word w = u h v (u, v in {0,1}*, h a head symbol) denotes the configuration
0^inf u [b] v 0^inf with the head on [b] in state q, where h = (q, b).  L = language of the DFA.

Checked conditions (all quantifications are exact, via DFA state sets):
  (C0) the word "A0" (blank tape, state A) is in L.
  (C1) no word u h v in L has a halting head h (undefined transition).
  (C2) for every u h v in L with h defined, the in-place successor word is in L:
       write b', move R, next q':  u h c v'  ->  u b' (q',c) v'     and   u h -> u b' (q',0)
       write b', move L, next q':  u' c h v  ->  u' (q',c) b' v     and   h v -> (q',0) b' v
Soundness: by induction every configuration reached from the blank tape has a word in L
(the successor word represents exactly the successor configuration), and by (C1) no reached
configuration is halting.  Hence the machine never halts.
"""
import json, sys

def parse_machine(m):
    rows = m.strip().split('_')
    n = len(rows)
    T = []
    for r in rows:
        row = []
        for b in range(2):
            t = r[3 * b: 3 * b + 3]
            if '-' in t:
                row.append(None)
            else:
                nx = ord(t[2]) - 65
                row.append(None if not (0 <= nx < n) else (int(t[0]), 1 if t[1] == 'R' else -1, nx))
        T.append(row)
    return n, T

def check(cert):
    n, T = parse_machine(cert['machine'])
    N = cert['nstates']; s0 = cert['start']; F = set(cert['accept']); d = cert['delta']
    nsym = 2 + 2 * n
    assert len(d) == N and all(len(row) == nsym for row in d), 'delta shape'
    assert all(0 <= x < N for row in d for x in row) and 0 <= s0 < N, 'delta range'
    H = lambda q, b: 2 + 2 * q + b

    # Pre = states reachable from s0 reading only {0,1}
    pre = {s0}; stack = [s0]
    while stack:
        s = stack.pop()
        for a in (0, 1):
            t = d[s][a]
            if t not in pre:
                pre.add(t); stack.append(t)

    # states from which some accepting state is reachable via {0,1}*
    coreach = set(F); changed = True
    while changed:
        changed = False
        for s in range(N):
            if s not in coreach and (d[s][0] in coreach or d[s][1] in coreach):
                coreach.add(s); changed = True

    incl_cache = {}
    def incl(x, y):
        """L01(x) subset of L01(y)  (suffix languages over {0,1}*)."""
        key = (x, y)
        if key in incl_cache: return incl_cache[key]
        seen = {key}; stack = [key]; ok = True
        while stack:
            a, b = stack.pop()
            if a in F and b not in F:
                ok = False; break
            for c in (0, 1):
                p = (d[a][c], d[b][c])
                if p not in seen:
                    seen.add(p); stack.append(p)
        incl_cache[key] = ok
        return ok

    # (C0)
    if d[s0][H(0, 0)] not in F:
        return False, 'C0: initial word A0 not accepted'
    for q in range(n):
        for b in range(2):
            h = H(q, b); tr = T[q][b]
            for s in pre:
                if tr is None:
                    if d[s][h] in coreach:
                        return False, f'C1: halting head {chr(65+q)}{b} reachable in L (prefix state {s})'
                    continue
                w, mv, q2 = tr
                if mv == 1:
                    for c in (0, 1):
                        t1 = d[d[s][h]][c]
                        t2 = d[d[s][w]][H(q2, c)]
                        if not incl(t1, t2):
                            return False, f'C2: right move {chr(65+q)}{b} c={c} prefix state {s}'
                    if d[s][h] in F and d[d[s][w]][H(q2, 0)] not in F:
                        return False, f'C2: right move {chr(65+q)}{b} at right end, prefix state {s}'
                else:
                    for c in (0, 1):
                        t1 = d[d[s][c]][h]
                        t2 = d[d[s][H(q2, c)]][w]
                        if not incl(t1, t2):
                            return False, f'C2: left move {chr(65+q)}{b} c={c} prefix state {s}'
            if tr is not None and tr[1] == -1:
                w, mv, q2 = tr
                if not incl(d[s0][h], d[d[s0][H(q2, 0)]][w]):
                    return False, f'C2: left move {chr(65+q)}{b} at left end'
    return True, 'closed, halt-free, contains initial configuration'

if __name__ == '__main__':
    certs = []
    for path in sys.argv[1:]:
        with open(path) as f:
            txt = f.read().strip()
        if txt.startswith('['):
            certs.extend(json.loads(txt))
        else:
            certs.extend(json.loads(l) for l in txt.split('\n') if l.strip())
    bad = 0
    for c in certs:
        ok, msg = check(c)
        print(('OK   ' if ok else 'FAIL ') + c['machine'] + '  ' + msg)
        bad += (not ok)
    sys.exit(1 if bad else 0)
