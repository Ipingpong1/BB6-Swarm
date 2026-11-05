#!/usr/bin/env python3
"""ngram_ctl.py — learn an n-gram closed-tape-language candidate certificate (for testing ctl_check.py).

Usage: python3 tools_s8/ngram_ctl.py <machine> <sim steps T> <k>  > cert.json
Simulates T steps, collects configuration words  u s v  (u = tape left of head without leading 0s,
v = tape from head without trailing 0s, s = state letter), pads with 0^(k-1) on both sides, and
takes G = set of all k-grams seen (plus 0^k).  The language L = {w : all k-grams of 0^(k-1) w 0^(k-1)
are in G} is regular; its DFA is emitted in ctl_check.py's JSON format.  ctl_check.py decides whether
it is a real certificate.  This is the classic "n-gram CPS" idea (bbchallenge), re-implemented for
referee testing only; no claim of novelty.
"""
import sys, json

def parse(m):
    tr = {}
    for i, p in enumerate(m.split('_')):
        for b in (0, 1):
            t = p[3*b:3*b+3]
            tr[(i, b)] = None if (t == '---' or t[2] in 'ZH') else (int(t[0]), 1 if t[1] == 'R' else -1, ord(t[2]) - 65)
    return tr

def main():
    m, T, k = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    tr = parse(m)
    tape = {}; pos = 0; st = 0
    G = set(); pad = '0' * (k - 1)
    G.add('0' * k)
    halted = False
    def word():
        if not tape: return 'A' if st == 0 else chr(65 + st)
        lo = min(tape); hi = max(tape)
        left = ''.join(str(tape.get(i, 0)) for i in range(lo, pos)).lstrip('0')
        right = ''.join(str(tape.get(i, 0)) for i in range(pos, hi + 1)).rstrip('0')
        return left + chr(65 + st) + right
    for step in range(T):
        w = pad + word() + pad
        for i in range(len(w) - k + 1): G.add(w[i:i+k])
        t = tr[(st, tape.get(pos, 0))]
        if t is None: halted = True; break
        wr, d, ns = t
        tape[pos] = wr; pos += d; st = ns
    if halted:
        print(json.dumps({"machine": m, "halted": True})); return
    # DFA: states = (k-1)-grams reachable; start = 0^(k-1); accept iff appending 0^(k-1) keeps grams in G
    start = pad; states = {start: 0}; trans = []; work = [start]
    alphabet = ['0', '1'] + [chr(65 + i) for i in range(len(m.split('_')))]
    while work:
        q = work.pop()
        for x in alphabet:
            g = q + x
            if g in G:
                q2 = g[1:]
                if q2 not in states: states[q2] = len(states); work.append(q2)
                trans.append([states[q], x, states[q2]])
    accept = []
    for q, idx in states.items():
        ok = True; cur = q
        for _ in range(k - 1):
            if cur + '0' not in G: ok = False; break
            cur = (cur + '0')[1:]
        if ok and any(c.isalpha() for c in q) or (ok and k == 1): accept.append(idx)
    # a word must contain exactly one state letter; grams seen guarantee at most one (they come from
    # real configurations) only if k is large enough — enforce by rejecting grams with 2 letters, and
    # require the accept state to have seen a letter: track letter-seen in the DFA state.
    # Simpler: build product with a 2-state "letter seen" automaton.
    n = len(states); trans2 = []; accept2 = []
    for q, x, q2 in trans:
        if x.isalpha():
            trans2.append([q, x, q2 + n])       # letter seen -> second copy
        else:
            trans2.append([q, x, q2]); trans2.append([q + n, x, q2 + n])
    for q, idx in states.items():
        ok = True; cur = q
        for _ in range(k - 1):
            if cur + '0' not in G: ok = False; break
            cur = (cur + '0')[1:]
        if ok: accept2.append(idx + n)
    print(json.dumps({"machine": m, "nfa": {"n": 2 * n, "start": [0], "accept": accept2, "trans": trans2},
                      "learner": f"ngram k={k} T={T}"}))

if __name__ == '__main__': main()
