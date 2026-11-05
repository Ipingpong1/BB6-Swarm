#!/usr/bin/env python3
"""ctl_check.py — s8-referee INDEPENDENT verifier for closed-tape-language (regular) NONHALT certificates.

Certificate (JSON file or stdin):
  {"machine": "1RB...", "nfa": {"n": <num states>, "start": [q,...], "accept": [q,...],
                                 "trans": [[q, "x", q2], ...]}}
Alphabet: "0","1" (tape symbols) and "A".."F" (the TM state, written immediately LEFT of the
head cell).  A word  u s v  (u,v in {0,1}*, s a state letter) denotes the configuration
   tape = 0^inf u [head on first symbol of v, or on a blank if v is empty] 0^inf,  TM in state s.
The certificate NFA is first replaced by one for ALL representatives of its configurations
(0* · {w : some zero-padding of w is in L} · 0*), which has the same configuration set; then
the language L must satisfy (all checked exactly, by automata constructions):
  (P) padding closure: 0L ⊆ L and L0 ⊆ L
  (S) start: L ∩ 0* A 0* ≠ ∅
  (H) no halting word: for every undefined (s,b): L ∩ Σ* s b Σ* = ∅ (and L ∩ Σ* s = ∅ if b=0)
  (C) step closure: for every defined (s,b)->(w,d,s'): image_{s,b}(L) ⊆ L, where
        d=R:  u s b v  ->  u w s' v          d=L:  u' c s b v -> u' s' c w v   (c in {0,1})
Given (P), every configuration has a representative with non-empty u and v, so (C) over those
representatives implies the configuration set is closed under the TM step; with (S),(H) the
machine never halts. Inclusion tests use on-the-fly subset construction of the certificate NFA;
if the determinised state space exceeds --limit the verdict is UNVERIFIED (never ACCEPT).
Exit 0 = ACCEPT (certificate proves NONHALT), 1 = REJECT, 2 = UNVERIFIED/error.
"""
import sys, json, collections

SYM = ['0', '1']
STATES = 'ABCDEF'

def parse_machine(m):
    tr = {}
    parts = m.strip().split('_')
    for i, p in enumerate(parts):
        for b in (0, 1):
            t = p[3*b:3*b+3]
            if t == '---' or t[2] in 'ZH':
                tr[(STATES[i], b)] = None
            else:
                tr[(STATES[i], b)] = (int(t[0]), t[1], t[2])
    return tr, len(parts)

class NFA:
    def __init__(self, n, start, accept, trans):
        self.n = n; self.start = frozenset(start); self.accept = frozenset(accept)
        self.d = collections.defaultdict(set)
        for q, x, q2 in trans:
            self.d[(q, x)].add(q2)
    def step(self, S, x):
        out = set()
        for q in S: out |= self.d.get((q, x), set())
        return frozenset(out)
    def accepts_set(self, S): return bool(S & self.accept)

def inclusion(M_start, M_accept, M_step, N, limit):
    """Check L(M) ⊆ L(N). M given by functional interface over its states (hashable);
    M_step(mstate, x) -> iterable of mstates. Returns (ok, witness)."""
    start = (M_start, N.start)
    seen = {start}; work = collections.deque([start]); parent = {start: None}
    alphabet = SYM + list(STATES)
    while work:
        ms, S = work.popleft()
        if M_accept(ms) and not N.accepts_set(S):
            # reconstruct witness word
            w = []; cur = (ms, S)
            while parent[cur] is not None:
                cur, x = parent[cur]; w.append(x)
            return False, ''.join(reversed(w))
        for x in alphabet:
            S2 = N.step(S, x)
            for ms2 in M_step(ms, x):
                nxt = (ms2, S2)
                if nxt not in seen:
                    if len(seen) >= limit: return None, 'state limit exceeded'
                    seen.add(nxt); parent[nxt] = ((ms, S), x); work.append(nxt)
    return True, None

def config_closure(N):
    """Return an NFA for ALL representatives of the configurations of L(N):
    0* · {w : ∃i,j 0^i w 0^j ∈ L(N)} · 0*.  Same configuration set as L(N) (sound), and now every
    configuration in the set has every zero-padding of its word in the language, so membership of an
    image word is exactly membership of its configuration."""
    # start' = states reachable from start via 0*; accept' = states reaching accept via 0*
    start = set(N.start); work = list(start)
    while work:
        q = work.pop()
        for q2 in N.d.get((q, '0'), ()):
            if q2 not in start: start.add(q2); work.append(q2)
    accept = set(N.accept); changed = True
    while changed:
        changed = False
        for (q, x), S in N.d.items():
            if x == '0' and q not in accept and S & accept: accept.add(q); changed = True
    P, Z = N.n, N.n + 1
    trans = [[q, x, q2] for (q, x), S in N.d.items() for q2 in S]
    for q in start:
        for (qq, x), S in N.d.items():
            if qq == q:
                for q2 in S: trans.append([P, x, q2])
    trans.append([P, '0', P]); trans.append([Z, '0', Z])
    for q in accept: trans.append([q, '0', Z])
    acc = set(accept) | {Z}
    if start & accept: acc.add(P)
    return NFA(N.n + 2, [P], sorted(acc), trans)

def check(cert, limit=2_000_000, verbose=True, start_steps=0):
    tr, ns = parse_machine(cert['machine'])
    nf = cert['nfa']
    N = config_closure(NFA(nf['n'], nf['start'], nf['accept'], nf['trans']))
    used_states = STATES[:ns]
    alphabet = SYM + list(used_states)
    # sanity: certificate must not use state letters outside the machine
    for (q, x), _ in N.d.items():
        if x not in alphabet: return 'REJECT', f'certificate uses symbol {x!r} not in alphabet'
    def report(tag, ok, wit):
        if verbose: print(f'  [{tag}] {"ok" if ok else ("UNVERIFIED" if ok is None else "FAIL")}' + (f' witness={wit}' if wit else ''))
    # (P) padding closure: 0L ⊆ L  and  L0 ⊆ L.  M = N with a prefix/suffix 0.
    # 0L: M reads '0' first then behaves as N.  states: ('pre',) then N-sets.
    def mstep_0L(ms, x):
        if ms == ('pre',): return [('N', N.start)] if x == '0' else []
        tag, S = ms; S2 = N.step(S, x); return [('N', S2)] if S2 else []
    ok, wit = inclusion(('pre',), lambda ms: ms != ('pre',) and N.accepts_set(ms[1]), mstep_0L, N, limit)
    report('P: 0L⊆L', ok, wit)
    if not ok: return ('UNVERIFIED' if ok is None else 'REJECT'), f'0L⊆L fails: {wit}'
    def mstep_L0(ms, x):
        tag, S = ms
        out = []
        if tag == 'N':
            S2 = N.step(S, x)
            if S2: out.append(('N', S2))
            if x == '0' and N.accepts_set(S): out.append(('done', frozenset()))
        return out
    ok, wit = inclusion(('N', N.start), lambda ms: ms[0] == 'done', mstep_L0, N, limit)
    report('P: L0⊆L', ok, wit)
    if not ok: return ('UNVERIFIED' if ok is None else 'REJECT'), f'L0⊆L fails: {wit}'
    # (S) start: some 0^i A 0^j in L — search the NFA for a path 0*A0* to accept.
    #     With start_steps=T0 > 0: simulate T0 steps instead (must not halt) and require that word in L.
    if start_steps:
        tape = {}; pos = 0; st = 'A'
        for _ in range(start_steps):
            t = tr[(st, tape.get(pos, 0))]
            if t is None: return 'REJECT', f'machine halts within the {start_steps} start steps'
            w, d, s2 = t; tape[pos] = w; pos += 1 if d == 'R' else -1; st = s2
        lo = min(list(tape) + [pos]); hi = max(list(tape) + [pos])
        word = ''.join(str(tape.get(i, 0)) for i in range(lo, pos)) + st + ''.join(str(tape.get(i, 0)) for i in range(pos, hi + 1))
        S = N.start
        for x in word: S = N.step(S, x)
        found = N.accepts_set(S)
        report(f'S: config after {start_steps} steps ∈ L', found, None if found else word)
        if not found: return 'REJECT', f'configuration after {start_steps} steps not in L: {word}'
    S = N.start
    seenS = set()
    found = False
    stack = [(S, 0)]
    while stack and not start_steps:
        S, phase = stack.pop()
        if (S, phase) in seenS: continue
        seenS.add((S, phase))
        if phase == 1 and N.accepts_set(S): found = True; break
        S0 = N.step(S, '0')
        if S0: stack.append((S0, phase))
        if phase == 0:
            SA = N.step(S, 'A')
            if SA: stack.append((SA, 1))
    if not start_steps:
        report('S: start∈L', found, None)
        if not found: return 'REJECT', 'start configuration not in L'
    # (H) no halting words: for undefined (s,b): L ∩ Σ* s b Σ* = ∅ ; for b=0 also L ∩ Σ* s = ∅
    for (s, b), t in tr.items():
        if t is not None: continue
        # reachability in N: any path to accept through 's' then str(b) (or 's' at end if b==0)
        # product with pattern automaton: phases 0 (before s), 1 (just read s), 2 (read s b)
        seenH = set(); stack = [(N.start, 0)]; bad = None
        while stack and bad is None:
            S, ph = stack.pop()
            if (S, ph) in seenH: continue
            seenH.add((S, ph))
            if ph == 2 and N.accepts_set(S): bad = 'reachable'
            if ph == 1 and b == 0 and N.accepts_set(S): bad = 'reachable (head on blank)'
            for x in alphabet:
                S2 = N.step(S, x)
                if not S2: continue
                if ph == 0: stack.append((S2, 0))
                if ph == 0 and x == s: stack.append((S2, 1))
                if ph == 1 and x == str(b): stack.append((S2, 2))
                if ph == 2: stack.append((S2, 2))
                if ph == 1 and b == 0 and x == '0': stack.append((S2, 1))  # s 0* still head on blank
        report(f'H: no halting word {s}{b}', bad is None, bad)
        if bad: return 'REJECT', f'halting configuration {s}{b} is in L ({bad})'
    # (C) step closure per transition
    for (s, b), t in tr.items():
        if t is None: continue
        w, d, s2 = t; w = str(w); bch = str(b)
        if d == 'R':
            # image word u w s2 v ; M state: (phase, S). phase0: reading u as N; on reading w in image,
            # N goes s then b; then image reads s2 (N unchanged); phase2: reading v.
            def mstep(ms, x, s=s, bch=bch, w=w, s2=s2):
                ph, S = ms; out = []
                if ph == 0:
                    S2 = N.step(S, x)
                    if S2: out.append((0, S2))
                    if x == w:
                        Sb = N.step(N.step(S, s), bch)
                        if Sb: out.append((1, Sb))
                elif ph == 1:
                    if x == s2: out.append((2, S))
                else:
                    S2 = N.step(S, x)
                    if S2: out.append((2, S2))
                return out
            macc = lambda ms: ms[0] == 2 and N.accepts_set(ms[1])
        else:
            # image word u' s2 c w v from u' c s b v.  phase0: read u' as N; read s2 (image) -> phase1,
            # read c (image) while N reads c,s -> phase2 ; read w (image) while N reads b -> phase3; read v.
            def mstep(ms, x, s=s, bch=bch, w=w, s2=s2):
                ph, S = ms; out = []
                if ph == 0:
                    S2 = N.step(S, x)
                    if S2: out.append((0, S2))
                    if x == s2: out.append((1, S))
                elif ph == 1:
                    if x in SYM:
                        S2 = N.step(N.step(S, x), s)
                        if S2: out.append((2, S2))
                elif ph == 2:
                    if x == w:
                        S2 = N.step(S, bch)
                        if S2: out.append((3, S2))
                else:
                    S2 = N.step(S, x)
                    if S2: out.append((3, S2))
                return out
            macc = lambda ms: ms[0] == 3 and N.accepts_set(ms[1])
        ok, wit = inclusion((0, N.start), macc, mstep, N, limit)
        report(f'C: closure {s}{b}->{w}{d}{s2}', ok, wit)
        if not ok: return ('UNVERIFIED' if ok is None else 'REJECT'), f'closure fails for {s}{b}: image word {wit} not in L'
    return 'ACCEPT', 'certificate proves NONHALT'

def main():
    args = sys.argv[1:]
    limit = 2_000_000; verbose = True
    if '--limit' in args: i = args.index('--limit'); limit = int(args[i+1]); del args[i:i+2]
    if '-q' in args: verbose = False; args.remove('-q')
    start_steps = 0
    if '--start-steps' in args: i = args.index('--start-steps'); start_steps = int(args[i+1]); del args[i:i+2]
    cert = json.load(open(args[0]) if args else sys.stdin)
    start_steps = start_steps or int(cert.get('start_steps', 0))
    if verbose: print('machine', cert['machine'], 'nfa states', cert['nfa']['n'])
    v, why = check(cert, limit, verbose, start_steps)
    print(v, why)
    sys.exit({'ACCEPT': 0, 'REJECT': 1}.get(v, 2))

if __name__ == '__main__': main()
