#!/usr/bin/env python3
"""INDEPENDENT checker for ASC (shape-closure) NONHALT certificates.  Self-contained: no imports of
other s6/s7 code (own macro stepper, own symbolic tape, own Fourier-Motzkin).

Certificate JSON: {"machine": str, "k": block size, "cert": [ {"shape": [q, dir, Lblocks, Rblocks],
                    "inv": [[[[var, coeff], ...], const], ...]}, ... ]}
A node's configurations: state q, the head facing `dir` ('R': the head is on the first cell of the
first right block; 'L': on the last cell of the first left block), left side = runs Lblocks[i]^(L_i)
from the head outward then 0^inf, right side likewise, with all counts L_i, R_i >= 1 integers and
satisfying every constraint sum(coeff*var) + const >= 0 in "inv".

Checked: (1) the blank-tape start (state 0, 'R', no runs) is a node; (2) for every node and every
integer assignment satisfying its constraints, one macro step (the base machine run inside the facing
block until it leaves the block) either never halts (loops inside the block, or runs forever into
0^inf in a fixed state/direction), or yields a configuration of some listed node (all constraints
entailed), and never halts.  Entailment / infeasibility are proven with Fourier-Motzkin over the
rationals plus integer gcd tightening (sound for integers).  Hence by induction the machine never halts.
"""
import json, sys
from math import gcd

def parse_machine(m):
    rows = m.strip().split('_'); n = len(rows); T = []
    for r in rows:
        row = []
        for b in range(2):
            t = r[3*b:3*b+3]
            if '-' in t: row.append(None)
            else:
                nx = ord(t[2]) - 65
                row.append(None if not (0 <= nx < n) else (int(t[0]), 1 if t[1] == 'R' else -1, nx))
        T.append(row)
    return T

def run_block(T, q, block, d):
    """Return ('halt',) | ('loop',) | ('exit', newblock, exitdir, newstate)."""
    tape = list(block); k = len(tape); pos = 0 if d == 'R' else k - 1; seen = set()
    while True:
        if pos < 0: return ('exit', tuple(tape), 'L', q)
        if pos >= k: return ('exit', tuple(tape), 'R', q)
        key = (q, pos, tuple(tape))
        if key in seen: return ('loop',)
        seen.add(key)
        tr = T[q][tape[pos]]
        if tr is None: return ('halt',)
        tape[pos] = tr[0]; pos += tr[1]; q = tr[2]

# ---- linear arithmetic: constraint = (dict var->int, const) meaning sum + const >= 0 ----
def norm(c):
    d, k = c
    d = {v: a for v, a in d.items() if a}
    if not d: return (d, k)
    g = 0
    for a in d.values(): g = gcd(g, abs(a))
    return ({v: a // g for v, a in d.items()}, k // g)

def key(c):
    return (tuple(sorted(c[0].items())), c[1])

def fm_infeasible(cons, limit=6000):
    S = {}
    for c in cons:
        c = norm(c)
        if not c[0]:
            if c[1] < 0: return True
            continue
        S[key(c)] = c
    while S:
        vs = {}
        for d, _ in S.values():
            for v, a in d.items():
                p = vs.setdefault(v, [0, 0]); p[0 if a > 0 else 1] += 1
        v = min(vs, key=lambda x: vs[x][0] * vs[x][1])
        pos = [c for c in S.values() if c[0].get(v, 0) > 0]
        neg = [c for c in S.values() if c[0].get(v, 0) < 0]
        new = {key(c): c for c in S.values() if c[0].get(v, 0) == 0}
        for p in pos:
            for q in neg:
                ap, aq = p[0][v], -q[0][v]
                d = {}
                for x, a in p[0].items(): d[x] = d.get(x, 0) + a * aq
                for x, a in q[0].items(): d[x] = d.get(x, 0) + a * ap
                del d[v]
                c = norm((d, p[1] * aq + q[1] * ap))
                if not c[0]:
                    if c[1] < 0: return True
                    continue
                new[key(c)] = c
                if len(new) > limit: return False
        S = new
    return False

def implies(P, c):
    d, k = c
    return fm_infeasible(P + [({v: -a for v, a in d.items()}, -k - 1)])

def substitute(c, ex):
    d, k = c; out = {}
    for v, a in d.items():
        for x, b in ex[v].items():
            if x == '#': k += a * b
            else: out[x] = out.get(x, 0) + a * b
    return (out, k)

# ---- symbolic tape: side = list of [block, expr] with the run nearest the head FIRST ----
def add_expr(a, b):
    r = dict(a)
    for x, c in b.items(): r[x] = r.get(x, 0) + c
    return r

def push_run(side, block, expr):
    zero = all(x == 0 for x in block)
    if side and side[0][0] == block:
        return [[block, add_expr(side[0][1], expr)]] + side[1:]
    if not side and zero:
        return []
    return [[block, expr]] + side

def node_constraints(shape, inv):
    q, d, Lb, Rb = shape
    P = [({f'L{i}': 1}, -1) for i in range(len(Lb))] + [({f'R{i}': 1}, -1) for i in range(len(Rb))]
    for co, k in inv:
        P.append(({v: a for v, a in co}, k))
    return P

def eq_values(C):
    lo, hi = {}, {}
    for d, k in C:
        if len(d) == 1:
            (v, a), = d.items()
            if a == 1: lo[v] = max(lo.get(v, -10**18), -k)
            if a == -1: hi[v] = min(hi.get(v, 10**18), k)
    return {v: lo[v] for v in lo if v in hi and lo[v] == hi[v]}

def residues_of(expr, R, mod):
    out = {expr.get('#', 0) % mod}
    for x, a in expr.items():
        if x == '#': continue
        out = {(o + a * r) % mod for o in out for r in R[x]}
    return out

def check(cert):
    T = parse_machine(cert['machine']); k = cert['k']
    mod = cert.get('mod')
    RES = {}
    nodes = {}
    for nd in cert['cert']:
        q, d, Lb, Rb = nd['shape']
        sh = (q, d, tuple(tuple(b) for b in Lb), tuple(tuple(b) for b in Rb))
        for side in (sh[2], sh[3]):
            assert all(len(b) == k and set(b) <= {0, 1} for b in side), 'bad block'
            assert all(side[i] != side[i+1] for i in range(len(side) - 1)), 'adjacent equal runs'
            assert not side or any(side[-1]), 'farthest run is all-zero'
        nodes[sh] = nd['inv']
        if mod:
            names = [f'L{i}' for i in range(len(sh[2]))] + [f'R{i}' for i in range(len(sh[3]))]
            r = nd['res']
            assert sorted(r) == sorted(names), 'residue table vars'
            RES[sh] = {v: set(x % mod for x in r[v]) for v in names}
    if (0, 'R', (), ()) not in nodes:
        return False, 'start node missing'
    if nodes[(0, 'R', (), ())]:
        P0 = node_constraints((0, 'R', (), ()), nodes[(0, 'R', (), ())])
        if any(not implies([], c) for c in P0):
            return False, 'start node constraints not satisfied by blank tape'
    zero = (0,) * k
    for sh, inv in nodes.items():
        q, d, Lb, Rb = sh
        P = node_constraints(sh, inv)
        if fm_infeasible(P): continue
        L = [[b, {f'L{i}': 1}] for i, b in enumerate(Lb)]
        R = [[b, {f'R{i}': 1}] for i, b in enumerate(Rb)]
        facing = R if d == 'R' else L
        blk = facing[0][0] if facing else zero
        res = run_block(T, q, blk, d)
        if res[0] == 'halt':
            return False, f'halting reachable from node {sh}'
        if res[0] == 'loop':
            continue
        _, nb, nd_, nq = res
        branches = []
        if not facing:
            if nd_ == d and nq == q:
                continue          # runs forever into 0^inf: reads all-zero blocks in the same state/direction
            L2, R2 = (push_run(L, nb, {'#': 1}), R) if nd_ == 'R' else (L, push_run(R, nb, {'#': 1}))
            branches.append(([], L2, R2))
        elif nd_ == d and nq == q:
            # chain: q facing B^n passes every copy, leaving nb^n behind (induction on n)
            run = facing[0]
            if d == 'R':
                branches.append(([], push_run(L, nb, run[1]), R[1:]))
            else:
                branches.append(([], L[1:], push_run(R, nb, run[1])))
        else:
            run = facing[0]; var = f'{"R" if d == "R" else "L"}0'
            rest_one = facing[1:]
            rest_more = [[run[0], add_expr(run[1], {'#': -1})]] + facing[1:]
            for C, rest in (([({var: 1}, -1), ({var: -1}, 1)], rest_one), ([({var: 1}, -2)], rest_more)):
                if d == 'R': Lx, Rx = L, rest
                else: Lx, Rx = rest, R
                if nd_ == 'R': Lx = push_run(Lx, nb, {'#': 1})
                else: Rx = push_run(Rx, nb, {'#': 1})
                branches.append((C, Lx, Rx))
        for C, L2, R2 in branches:
            PC = P + C
            Rsrc = None
            if mod:
                Rsrc = {v: set(rs) for v, rs in RES[sh].items()}
                bad = False
                for v, val in eq_values(C).items():
                    if val % mod not in Rsrc[v]: bad = True
                    Rsrc[v] = {val % mod}
                if bad: continue
            if C and fm_infeasible(PC): continue
            tsh = (nq, nd_, tuple(b for b, _ in L2), tuple(b for b, _ in R2))
            if tsh not in nodes:
                return False, f'successor shape {tsh} of {sh} not in certificate'
            ex = {}
            for i, (b, e) in enumerate(L2): ex[f'L{i}'] = e
            for i, (b, e) in enumerate(R2): ex[f'R{i}'] = e
            for c in node_constraints(tsh, nodes[tsh]):
                if not implies(PC, substitute(c, ex)):
                    return False, f'edge {sh} -> {tsh}: constraint {c} not entailed'
            if mod:
                for v, e in ex.items():
                    if not residues_of(e, Rsrc, mod) <= RES[tsh][v]:
                        return False, f'edge {sh} -> {tsh}: residues of {v} not contained'
    return True, f'closed: {len(nodes)} nodes'

if __name__ == '__main__':
    bad = 0
    for path in sys.argv[1:]:
        for line in open(path):
            if not line.strip(): continue
            c = json.loads(line)
            ok, msg = check(c)
            print(('OK   ' if ok else 'FAIL ') + c['machine'] + '  ' + msg)
            bad += not ok
    sys.exit(1 if bad else 0)
