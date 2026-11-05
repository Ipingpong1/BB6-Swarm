#!/usr/bin/env python3
"""test_ctl_check.py — differential self-test of ctl_check.py (the referee's own verifier must not
accept too much).  For random small machines and candidate certificates (random NFAs and n-gram
learned ones):
  * if ctl_check says ACCEPT: simulate the TM for 5000 steps; it must not halt, and every reached
    configuration's word must be in L (brute-force membership); also brute-force closure on all words
    of L up to length MAXLEN.
  * if ctl_check says REJECT with a closure/padding witness: confirm the witness is really not in L.
Usage: python3 tools_s8/test_ctl_check.py <trials> <seed>
"""
import sys, random, json, io, contextlib
sys.path.insert(0, 'tools_s8')
import ctl_check as C
import subprocess

def nfa_accepts(N, w):
    S = N.start
    for x in w:
        S = N.step(S, x)
        if not S: return False
    return N.accepts_set(S)

def norm(u, s, v):
    return u.lstrip('0') + s + v.rstrip('0')

def sim_words(m, T):
    tr, ns = C.parse_machine(m)
    tape = {}; pos = 0; st = 'A'; out = []
    for _ in range(T):
        if tape:
            lo, hi = min(tape), max(tape)
            u = ''.join(str(tape.get(i, 0)) for i in range(lo, pos)); v = ''.join(str(tape.get(i, 0)) for i in range(pos, hi + 1))
        else: u = v = ''
        out.append(norm(u, st, v))
        t = tr[(st, tape.get(pos, 0))]
        if t is None: return out, True
        w, d, s2 = t; tape[pos] = w; pos += 1 if d == 'R' else -1; st = s2
    return out, False

def words_upto(N, alphabet, maxlen):
    # enumerate all words accepted by N up to maxlen with exactly one state letter
    res = []
    def rec(S, w, seen_letter):
        if len(w) > maxlen: return
        if seen_letter and N.accepts_set(S): res.append(w)
        for x in alphabet:
            if x.isalpha() and seen_letter: continue
            S2 = N.step(S, x)
            if S2: rec(S2, w + x, seen_letter or x.isalpha())
    rec(N.start, '', False)
    return res

def step_word(tr, w):
    i = next(j for j, c in enumerate(w) if c.isalpha())
    u, s, v = w[:i], w[i], w[i+1:]
    b = int(v[0]) if v else 0
    t = tr[(s, b)]
    if t is None: return 'HALT'
    wr, d, s2 = t; wr = str(wr)
    if d == 'R': return norm(u + wr, s2, v[1:])
    c = u[-1] if u else '0'; u2 = u[:-1]
    return norm(u2, s2, c + wr + v[1:])

def random_machine(rng, ns):
    g = []
    for i in range(ns):
        p = ''
        for b in range(2):
            if rng.random() < 0.12: p += '---'
            else: p += rng.choice('01') + rng.choice('LR') + chr(65 + rng.randrange(ns))
        g.append(p)
    g[0] = '1RB' + g[0][3:] if ns > 1 else g[0]
    return '_'.join(g)

def random_nfa(rng, ns, alphabet):
    n = rng.randrange(1, 5)
    trans = [[q, x, rng.randrange(n)] for q in range(n) for x in alphabet if rng.random() < 0.7]
    return {"n": n, "start": [0], "accept": sorted(rng.sample(range(n), rng.randrange(1, n + 1))), "trans": trans}

def main():
    trials, seed = int(sys.argv[1]), int(sys.argv[2])
    rng = random.Random(seed)
    accepts = rejects = unver = bugs = 0
    for t in range(trials):
        ns = rng.randrange(2, 4)
        m = random_machine(rng, ns)
        alphabet = ['0', '1'] + [chr(65 + i) for i in range(ns)]
        if rng.random() < 0.5:
            cert = {"machine": m, "nfa": random_nfa(rng, ns, alphabet)}
        else:
            k = rng.randrange(2, 5)
            r = subprocess.run(['python3', 'tools_s8/ngram_ctl.py', m, '300', str(k)], capture_output=True, text=True)
            try: cert = json.loads(r.stdout)
            except Exception: continue
            if 'nfa' not in cert: continue
        tr, _ = C.parse_machine(m)
        N = C.config_closure(C.NFA(cert['nfa']['n'], cert['nfa']['start'], cert['nfa']['accept'], cert['nfa']['trans']))
        with contextlib.redirect_stdout(io.StringIO()):
            v, why = C.check(cert, limit=200000, verbose=False)
        if v == 'ACCEPT':
            accepts += 1
            words, halted = sim_words(m, 5000)
            if halted: bugs += 1; print('BUG: ACCEPT but machine halts', m, cert); continue
            for w in words:
                if not nfa_accepts(N, w):
                    bugs += 1; print('BUG: ACCEPT but reached word not in L', m, w, cert); break
            # brute-force closure on short words
            for w in words_upto(N, alphabet, 7):
                img = step_word(tr, w)
                if img == 'HALT': bugs += 1; print('BUG: ACCEPT but halting word in L', m, w); break
                if not nfa_accepts(N, img):
                    bugs += 1; print('BUG: ACCEPT but closure violated', m, w, '->', img, cert); break
        elif v == 'REJECT':
            rejects += 1
            if 'image word' in why:
                wit = why.split('image word ')[1].split(' ')[0]
                if nfa_accepts(N, wit): bugs += 1; print('BUG: REJECT witness is actually in L', m, wit, cert)
        else: unver += 1
    print(f'trials={trials} accept={accepts} reject={rejects} unverified={unver} BUGS={bugs}')
    sys.exit(1 if bugs else 0)

if __name__ == '__main__': main()
