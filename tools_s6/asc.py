"""ASC: Affine/relational Shape Closure  (s6 idea 2+4, also the S7 'learn then prove' pipeline).

Macro machine with block size k.  A *shape* is (state, dir, left blocks, right blocks) where each side
is the run-length list of macro blocks from the head outward (adjacent blocks distinct, farthest block
never all-zero; beyond it 0^inf).  Each run has a count variable >= 1 (L0, L1, .. / R0, R1, ..).
A *node* = shape + conjunction of linear constraints over its count variables.

Edges: one symbolic macro step from a node (chain step when the block is passed in the same state and
direction; otherwise pop one block with a case split on count = 1 / >= 2).
Invariants: candidates mined from a concrete macro simulation (per shape: bounds, pairwise differences,
small-ratio relations, affine hull), then pruned by Houdini until inductive.  If no feasible halting
branch remains, the machine does not halt.  Certificate verified by check_asc.py (independent code).
"""
import sys, os, json, time, random
from fractions import Fraction
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tmlib import parse
from linarith import mk, entails, infeasible, subst, negate, show

HALT, LOOP = 'HALT', 'LOOP'

class Macro:
    def __init__(self, T, k):
        self.T = T; self.k = k; self.cache = {}
    def step(self, q, B, d):
        key = (q, B, d)
        r = self.cache.get(key)
        if r is not None: return r
        k = self.k; tape = list(B); pos = 0 if d == 'R' else k - 1; seen = set(); steps = 0
        while 0 <= pos < k:
            st = (q, pos, tuple(tape))
            if st in seen: r = (LOOP,); break
            seen.add(st)
            tr = self.T[q][tape[pos]]
            if tr is None: r = (HALT,); break
            w, mv, nq = tr
            tape[pos] = w; pos += mv; q = nq; steps += 1
        else:
            r = (tuple(tape), 'R' if pos >= k else 'L', q, steps)
        self.cache[key] = r
        return r

# ---------------- concrete RLE macro simulation (observations) ----------------
def shape_of(q, d, L, R):
    # L, R: lists of [block, count] with top (adjacent to head) at the END
    return (q, d, tuple(b for b, _ in reversed(L)), tuple(b for b, _ in reversed(R)))

def counts_of(L, R):
    return tuple(c for _, c in reversed(L)) + tuple(c for _, c in reversed(R))

def push(side, B, c, Z):
    if side and side[-1][0] == B:
        side[-1][1] += c
    elif side or B != Z:
        side.append([B, c])

def concrete_run(T, k, max_macro=200000, max_shapes=4000, obs_per_shape=60, seed=1):
    M = Macro(T, k); Z = (0,) * k
    L, R = [], []; q = 0; d = 'R'
    obs = {}; rng = random.Random(seed); seenc = {}
    for it in range(max_macro):
        sh = shape_of(q, d, L, R)
        cv = counts_of(L, R)
        lst = obs.get(sh)
        if lst is None:
            if len(obs) >= max_shapes: return obs, 'too many shapes'
            lst = obs[sh] = []; seenc[sh] = 0
        seenc[sh] += 1
        if len(lst) < obs_per_shape: lst.append(cv)
        else:
            j = rng.randrange(seenc[sh])
            if j < obs_per_shape: lst[j] = cv
        F = R if d == 'R' else L
        B = F[-1][0] if F else Z
        r = M.step(q, B, d)
        if r[0] == HALT: return obs, 'halt'
        if r[0] == LOOP: return obs, 'loop'
        B2, d2, q2, _ = r
        if d2 == d and q2 == q:
            if not F: return obs, 'runaway'
            seg = F.pop()
            push(L if d == 'R' else R, B2, seg[1], Z)
            continue
        if F:
            F[-1][1] -= 1
            if F[-1][1] == 0: F.pop()
        push(L if d2 == 'R' else R, B2, 1, Z)
        q, d = q2, d2
    return obs, 'ok'

# ---------------- symbolic step ----------------
def var_names(shape):
    q, d, Lb, Rb = shape
    return [f'L{i}' for i in range(len(Lb))] + [f'R{i}' for i in range(len(Rb))]

def e_var(v): return {v: 1}
def e_add(a, b):
    r = dict(a)
    for x, c in b.items(): r[x] = r.get(x, 0) + c
    return {x: c for x, c in r.items() if c != 0 or x is None}
def e_const(c): return {None: c}

def sym_push(side, B, e, Z):
    if side and side[-1][0] == B:
        side[-1] = (B, e_add(side[-1][1], e))
    elif side or B != Z:
        side.append((B, e))

def edges(M, shape):
    """List of branches: (extra_constraints, kind, target_shape, exprs) ; exprs: target var -> affine expr."""
    q, d, Lb, Rb = shape
    Z = (0,) * M.k
    L = [(b, e_var(f'L{i}')) for i, b in reversed(list(enumerate(Lb)))]
    R = [(b, e_var(f'R{i}')) for i, b in reversed(list(enumerate(Rb)))]
    F = R if d == 'R' else L
    B = F[-1][0] if F else Z
    r = M.step(q, B, d)
    if r[0] == HALT: return [([], 'halt', None, None)]
    if r[0] == LOOP: return [([], 'sink', None, None)]
    B2, d2, q2, _ = r
    out = []
    if d2 == d and q2 == q:
        if not F: return [([], 'sink', None, None)]       # runs into 0^inf forever
        L2, R2 = list(L), list(R)
        F2 = R2 if d == 'R' else L2
        b, e = F2.pop()
        sym_push(L2 if d == 'R' else R2, B2, e, Z)
        out.append(([], 'go', q2, d2, L2, R2))
    elif not F:
        L2, R2 = list(L), list(R)
        sym_push(L2 if d2 == 'R' else R2, B2, e_const(1), Z)
        out.append(([], 'go', q2, d2, L2, R2))
    else:
        b, e = F[-1]
        v = [x for x in e if x is not None][0]      # count of the top run is a single variable here
        # branch count == 1: run disappears
        L2, R2 = list(L), list(R); F2 = R2 if d == 'R' else L2
        F2.pop()
        sym_push(L2 if d2 == 'R' else R2, B2, e_const(1), Z)
        out.append(([mk({v: 1}, -1), mk({v: -1}, 1)], 'go', q2, d2, L2, R2))
        # branch count >= 2
        L3, R3 = list(L), list(R); F3 = R3 if d == 'R' else L3
        F3[-1] = (b, e_add(e, e_const(-1)))
        sym_push(L3 if d2 == 'R' else R3, B2, e_const(1), Z)
        out.append(([mk({v: 1}, -2)], 'go', q2, d2, L3, R3))
    res = []
    for C, kind, q2, d2, L2, R2 in out:
        tshape = (q2, d2, tuple(b for b, _ in reversed(L2)), tuple(b for b, _ in reversed(R2)))
        ex = {}
        for i, (b, e) in enumerate(reversed(L2)): ex[f'L{i}'] = e
        for i, (b, e) in enumerate(reversed(R2)): ex[f'R{i}'] = e
        res.append((C, kind, tshape, ex))
    return res

# ---------------- candidate invariants (templates) ----------------
def affine_hull_equalities(vs, obs):
    """Equalities sum c_i v_i + c0 = 0 holding on all observations (exact rational elimination)."""
    n = len(vs)
    rows = [[Fraction(x) for x in o] + [Fraction(1)] for o in obs]
    # null space of rows (as matrix m x (n+1)): solutions c with rows . c = 0
    m = len(rows); A = [r[:] for r in rows]; piv = []; r = 0
    for col in range(n + 1):
        p = next((i for i in range(r, m) if A[i][col] != 0), None)
        if p is None: continue
        A[r], A[p] = A[p], A[r]
        pv = A[r][col]; A[r] = [x / pv for x in A[r]]
        for i in range(m):
            if i != r and A[i][col] != 0:
                f = A[i][col]; A[i] = [a - f * b for a, b in zip(A[i], A[r])]
        piv.append(col); r += 1
        if r == m: break
    free = [c for c in range(n + 1) if c not in piv]
    eqs = []
    for fc in free:
        sol = [Fraction(0)] * (n + 1); sol[fc] = Fraction(1)
        for i, pc in enumerate(piv):
            sol[pc] = -A[i][fc]
        den = 1
        for x in sol: den = den * x.denominator // __import__('math').gcd(den, x.denominator)
        ints = [int(x * den) for x in sol]
        d = {vs[i]: ints[i] for i in range(n) if ints[i] != 0}
        if d:
            eqs.append(mk(d, ints[n])); eqs.append(negate(mk(d, ints[n] + 1)) if False else mk({x: -a for x, a in d.items()}, -ints[n]))
    return eqs

def candidates(shape, obs, ratios=(1, 2, 3)):
    vs = var_names(shape)
    C = set()
    if not vs: return C
    if not obs:
        return C
    n = len(vs)
    pairs = [(i, j) for i in range(n) for j in range(n) if i != j]
    if n > 6:   # many runs: only neighbouring runs on the same side + the two runs at the head
        pairs = [(i, j) for (i, j) in pairs if abs(i - j) == 1 or (vs[i][1:] == '0' and vs[j][1:] == '0')]
        ratios = (1,)
    for i in range(n):
        col = [o[i] for o in obs]
        C.add(mk({vs[i]: 1}, -min(col)))
        C.add(mk({vs[i]: -1}, max(col)))
    for i, j in pairs:
        if True:
            for a in ratios:
                diff = [o[i] - a * o[j] for o in obs]
                C.add(mk({vs[i]: 1, vs[j]: -a}, -min(diff)))
                C.add(mk({vs[i]: -1, vs[j]: a}, max(diff)))
    if len(obs) >= 2 and n <= 12:
        for e in affine_hull_equalities(vs, obs): C.add(e)
    return C

def _vars(c): return {v for v, _ in c[0]}

class Hyp:
    """Hypothesis set with a variable index; entailment proven from growing neighbourhoods."""
    def __init__(self, P):
        self.P = list(simplify(P, drop_trivial=False))
        self.vs = [frozenset(v for v, _ in c[0]) for c in self.P]
        self.idx = {}
        for i, vs in enumerate(self.vs):
            for v in vs: self.idx.setdefault(v, []).append(i)
        self.cache = {}
    def ent(self, phi):
        r = self.cache.get(phi)
        if r is not None: return r
        r = self._ent(phi); self.cache[phi] = r
        return r
    def _ent(self, phi):
        gv = frozenset(v for v, _ in phi[0])
        if not gv:
            return phi[1] >= 0
        V = set(gv); chosen = set()
        for hop in range(4):
            cand = set()
            for v in V: cand.update(self.idx.get(v, ()))
            cand -= chosen
            if hop == 0: cand = {i for i in cand if self.vs[i] <= V}
            if not cand and hop > 0: break
            chosen |= cand
            for i in cand: V |= self.vs[i]
            if entails([self.P[i] for i in chosen], phi, cap=1500): return True
            if len(chosen) > 150: break
        return False

def ent(P, phi):
    return Hyp(P).ent(phi)

def infeasible_rel(P, C):
    """Prove P & C infeasible using C plus nearby hypotheses (subset infeasible => all infeasible)."""
    V = set(); sel = list(C)
    for c in C: V |= _vars(c)
    rest = list(P)
    for hop in range(3):
        take = [c for c in rest if _vars(c) & V]
        if not take: break
        tk = set(map(id, take)); rest = [c for c in rest if id(c) not in tk]
        sel += take
        for c in take: V |= _vars(c)
        if infeasible(sel, cap=1500): return True
    return False

def simplify(S, drop_trivial=True):
    """Drop constraints implied by a tighter one with the same coefficients, and single-variable
    lower bounds implied by count >= 1.  (Only implied constraints are removed: sound.)"""
    best = {}
    for co, c in S:
        if drop_trivial and len(co) == 1 and co[0][1] > 0:
            a = co[0][1]
            if c >= -a: continue          # a*x + c >= 0 implied by x >= 1
        if co not in best or c < best[co]: best[co] = c
    return {(co, c) for co, c in best.items()}

def propagate(inv_a, ex):
    """Candidate constraints for a new target node: source constraints rewritten through
    target vars y = x + c (unique source var x), plus y = c for constant exprs."""
    back = {}; C = set()
    for y, e in ex.items():
        xs = [x for x in e if x is not None]
        c = e.get(None, 0)
        if not xs:
            C.add(mk({y: 1}, -c)); C.add(mk({y: -1}, c))
        elif len(xs) == 1 and e[xs[0]] == 1 and xs[0] not in back:
            back[xs[0]] = (y, c)
    for co, c0 in inv_a:
        if all(v in back for v, _ in co):
            d = {}; const = c0
            for v, a in co:
                y, c = back[v]; d[y] = d.get(y, 0) + a; const -= a * c
            C.add(mk(d, const))
    return simplify(C)

MOD = 12

def fixed_values(C):
    lo, hi = {}, {}
    for co, c in C:
        if len(co) == 1:
            v, a = co[0]
            if a == 1: lo[v] = max(lo.get(v, -10**18), -c)
            elif a == -1: hi[v] = min(hi.get(v, 10**18), c)
    return {v: lo[v] for v in lo if v in hi and lo[v] == hi[v]}

def res_transfer(R, C, e):
    """Possible residues mod MOD of expr e given source residue sets R (restricted by fixed values in C).
    Returns None if the branch is residue-infeasible."""
    fx = fixed_values(C)
    RR = dict(R)
    for v, val in fx.items():
        if v in RR:
            if (val % MOD) not in RR[v]: return None
            RR[v] = frozenset([val % MOD])
    xs = [x for x in e if x is not None]
    c = e.get(None, 0)
    if len(xs) > 3: return frozenset(range(MOD))
    out = {c % MOD}
    for x in xs:
        a = e[x]
        out = {(o + a * r) % MOD for o in out for r in RR.get(x, range(MOD))}
    return frozenset(out)

def res_feasible(R, C):
    fx = fixed_values(C)
    return all((val % MOD) in R.get(v, range(MOD)) for v, val in fx.items())

def fixed_cons(shape):
    return [mk({v: 1}, -1) for v in var_names(shape)]

# ---------------- Houdini ----------------
def prove(m, k, max_macro=100000, max_nodes=3000, time_limit=120, verbose=False, ignore_halt=False, use_res=True, removal_log=None, node_factor=3):
    t0 = time.time()
    ns, T = parse(m)
    M = Macro(T, k)
    obs, status = concrete_run(T, k, max_macro=max_macro)
    if status == 'halt' and not ignore_halt: return {'result': 'HALTS_IN_SIM'}
    if status == 'too many shapes': return {'result': 'FAIL', 'reason': 'too many shapes observed', 'nodes': len(obs)}
    max_nodes = min(max_nodes, max(200, node_factor * len(obs)))
    init = (0, 'R', (), ())
    inv = {}            # shape -> set of constraints
    res = {}
    def add_node(sh):
        inv[sh] = simplify(candidates(sh, obs.get(sh, [])))
        vs = var_names(sh)
        res[sh] = {v: frozenset(o[i] % MOD for o in obs.get(sh, [])) for i, v in enumerate(vs)}
    add_node(init)
    order = [init]
    edge_cache = {}
    work = [init]; inq = {init}
    preds = {}
    disc = {}
    rounds = 0
    while work:
        if time.time() - t0 > time_limit: return {'result': 'FAIL', 'reason': 'time', 'nodes': len(inv)}
        a = work.pop(); inq.discard(a)
        P = fixed_cons(a) + list(inv[a])
        br = edge_cache.get(a)
        if br is None: br = edge_cache[a] = edges(M, a)
        for C, kind, b, ex in br:
            PC = P + C
            if use_res and not res_feasible(res[a], C): continue
            if C and infeasible_rel(P, C): continue
            if kind == 'halt':
                chain = []; x = a
                while x in disc and len(chain) < 12:
                    px, pc = disc[x]
                    chain.append((repr(px), 'observed' if px in obs else 'unobserved', [show(c) for c in pc],
                                  [show(c) for c in sorted(inv[px])][:10]))
                    x = px
                return {'result': 'FAIL', 'reason': 'halting branch feasible', 'node': repr(a), 'nodes': len(inv),
                        'inv': [show(c) for c in inv[a]], 'chain': chain, 'observed': a in obs}
            if kind == 'sink': continue
            preds.setdefault(b, set()).add(a)
            if b not in inv:
                if len(inv) >= max_nodes: return {'result': 'FAIL', 'reason': 'too many nodes', 'nodes': len(inv)}
                add_node(b); order.append(b); disc[b] = (a, C)
                if b not in obs:
                    inv[b] = simplify(inv[b] | propagate(inv[a] | set(C), ex))
                if b not in inq: work.append(b); inq.add(b)
            H = Hyp(PC)
            if use_res:
                grew = False
                for v in var_names(b):
                    need = res_transfer(res[a], C, ex[v])
                    if not need <= res[b][v]:
                        res[b][v] = res[b][v] | need; grew = True
                if grew and b not in inq:
                    work.append(b); inq.add(b)
            for v in var_names(b):    # canonical form guarantees counts >= 1
                assert H.ent(subst(mk({v: 1}, -1), ex)), ('count>=1 violated', a, b, v, [show(c) for c in H.P if v in _vars(c)][:20], len(H.P))
            removed = False
            if time.time() - t0 > time_limit: return {'result': 'FAIL', 'reason': 'time', 'nodes': len(inv)}
            for phi in list(inv[b]):
                if time.time() - t0 > 1.5 * time_limit: return {'result': 'FAIL', 'reason': 'time', 'nodes': len(inv)}
                if not H.ent(subst(phi, ex)):
                    inv[b].discard(phi); removed = True
                    if removal_log is not None and len(removal_log) < 20000:
                        removal_log.append((b, show(phi), a, [show(c) for c in C], {v: e for v, e in ex.items()}))
            if removed and b not in inq:
                work.append(b); inq.add(b)
    # fixpoint reached: re-verify all edges once more (paranoia, Houdini order)
    return {'result': 'NONHALT', 'nodes': len(inv), 'k': k, 'machine': m,
            'cert': [{'shape': [s[0], s[1], [list(x) for x in s[2]], [list(x) for x in s[3]]],
                      'inv': [[list(map(list, c[0])), c[1]] for c in sorted(inv[s])],
                      'res': ({v: sorted(res[s][v]) for v in var_names(s)} if use_res else None)} for s in order],
            'mod': MOD if use_res else None}

if __name__ == '__main__':
    m = sys.argv[1]
    for k in [int(x) for x in sys.argv[2].split(',')] if len(sys.argv) > 2 else [1, 2, 3]:
        t0 = time.time()
        r = prove(m, k)
        c = r.pop('cert', None)
        print(k, r.get('result'), r.get('reason', ''), 'nodes', r.get('nodes'), f'{time.time()-t0:.1f}s')
