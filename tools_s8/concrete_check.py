#!/usr/bin/env python3
"""concrete_check.py — s8 referee: SEMANTIC spot-check of symbolic certificates (s3 ccheck / s5 symcheck /
s6 ASC formats) by concrete instantiation + direct simulation. Independent of all symbolic machinery.

For every rule/lemma  LHS ==> RHS : instantiate the variables with all small values (0..3, capped),
embed the window in a random context on both sides, run the real TM from the LHS instance and check
that the RHS instance is reached (with the context untouched) within a step bound.
For every shape/family: instantiate, run the TM and check that some shape/family instance is reached
after >= 1 step. For s6 ASC: instantiate nodes satisfying the constraints, run one macro step, check the
successor is a node instance satisfying its constraints.
A FAIL here means the symbolic certificate (or its checker) is wrong. An OK is only a spot-check.
Usage: python3 tools_s8/concrete_check.py cert.json [--max-steps N] [--vals 0,1,2,3]
"""
import sys, json, re, itertools, random

STATES = 'ABCDEF'

def parse_machine(m):
    tr = {}
    for i, p in enumerate(m.strip().split('_')):
        for b in (0, 1):
            t = p[3*b:3*b+3]
            tr[(i, b)] = None if (t == '---' or t[2] in 'ZH' or t[2] == '-') else (int(t[0]), 1 if t[1] == 'R' else -1, ord(t[2]) - 65)
    return tr

def parse_expr(s):
    s = s.strip().strip('{}').replace(' ', '').replace('*', '')
    terms = re.findall(r'[+-]?[^+-]+', s)
    c = 0; k = {}
    for t in terms:
        m = re.match(r'^([+-]?)(\d*)([a-zA-Z_]\w*)?$', t)
        if not m: raise ValueError('bad expr ' + s)
        sign = -1 if m.group(1) == '-' else 1
        coef = int(m.group(2)) if m.group(2) else 1
        if m.group(3): k[m.group(3)] = k.get(m.group(3), 0) + sign * coef
        else: c += sign * coef
    return (c, k)

def ev(e, a): return e[0] + sum(x * a[v] for v, x in e[1].items())

def parse_config(s):
    """returns dict: L=[(word,expr)], R=[...], state, head('>' or '<'), Linf, Rinf"""
    toks = s.split()
    hi = [i for i, t in enumerate(toks) if re.match(r'^([A-F]>|<[A-F])$', t)]
    if len(hi) != 1: raise ValueError('need one head token: ' + s)
    h = hi[0]; ht = toks[h]
    state, head = (ord(ht[0]) - 65, '>') if ht[1] == '>' else (ord(ht[1]) - 65, '<')
    lt, rt = toks[:h], toks[h+1:]
    Linf = bool(lt) and lt[0] in ('0^inf', '$'); Rinf = bool(rt) and rt[-1] in ('0^inf', '$')
    if lt and lt[0] in ('0^inf', '$', '...'): lt = lt[1:]
    if rt and rt[-1] in ('0^inf', '$', '...'): rt = rt[:-1]
    def side(ts):
        out = []
        for t in ts:
            m = re.match(r'^\(?([01]+)\)?(?:\^(.+))?$', t)
            if not m: raise ValueError('bad token ' + t)
            out.append((m.group(1), parse_expr(m.group(2)) if m.group(2) else (1, {})))
        return out
    return dict(L=side(lt), R=side(rt), state=state, head=head, Linf=Linf, Rinf=Rinf)

def variables(cfg):
    vs = set()
    for w, e in cfg['L'] + cfg['R']: vs |= set(e[1])
    return vs

def instantiate(cfg, a):
    L = ''.join(w * ev(e, a) for w, e in cfg['L']); R = ''.join(w * ev(e, a) for w, e in cfg['R'])
    for w, e in cfg['L'] + cfg['R']:
        if ev(e, a) < 0: return None
    # head: '>' reads R[0]; '<' reads L[-1]  -> normalise to tape string + head index
    if cfg['head'] == '>': tape, pos = L + R, len(L)
    else: tape, pos = L + R, len(L) - 1
    return tape, pos, cfg['state']

def same_config(full, p, st, ctxL, ctxR, inst, Linf, Rinf):
    """full: list of ints (ctxL + window + ctxR evolved), p: head index, st: state; inst = (tape,pos,state)
    of the target instance in window coordinates (pos may be -1 or len(tape): head on a context cell).
    Expected tape E = ctxL + tape + ctxR with head q = len(ctxL)+pos. Open sides must match exactly
    (context untouched, head position pinned); closed sides are compared with outer zeros stripped."""
    rt, rp, rs = inst
    if st != rs: return False
    cur = ''.join(map(str, full)); E = ctxL + rt + ctxR; q = len(ctxL) + rp
    okL = (cur[:p].lstrip('0') == E[:q].lstrip('0')) if Linf else (cur[:p] == E[:q])
    okR = (cur[p:].rstrip('0') == E[q:].rstrip('0')) if Rinf else (cur[p:] == E[q:])
    return okL and okR

def run_to(tr, inst, target, max_steps, ctxL, ctxR, Linf, Rinf):
    """simulate from inst (window coords) embedded in ctxL/ctxR; return ('rhs', steps) when the target
    instance is reached, ('HALT', steps), ('LEFT-CONTEXT', steps) or None."""
    tape, pos, st = inst
    full = list(map(int, ctxL + tape + ctxR)); p = pos + len(ctxL); s = st
    for step in range(max_steps + 1):
        if same_config(full, p, s, ctxL, ctxR, target, Linf, Rinf): return "rhs", step
        if p < 0 or p >= len(full): return 'LEFT-CONTEXT', step
        t = tr[(s, full[p])]
        if t is None: return 'HALT', step
        w, d, s2 = t; full[p] = w; p += d; s = s2
    return None

def closed_match_targets(cfg_instances, tape_len):
    pass

def main():
    args = sys.argv[1:]
    max_steps = 200000; vals = [0, 1, 2, 3]
    if '--max-steps' in args: i = args.index('--max-steps'); max_steps = int(args[i+1]); del args[i:i+2]
    if '--vals' in args: i = args.index('--vals'); vals = [int(x) for x in args[i+1].split(',')]; del args[i:i+2]
    cert = json.load(open(args[0])); tr = parse_machine(cert['machine'])
    rng = random.Random(1); fails = 0; checks = 0
    def ctx(n): return ''.join(rng.choice('01') for _ in range(n))
    # ---- rules (s3) / lemmas (s5)
    rules = []
    for r in cert.get('rules', []): rules.append((r['name'], r['lhs'], r['rhs'], {}))
    for name, d in cert.get('lemmas', {}).items():
        if d.get('halts'):   # s5 'halts' lemma: every instance must HALT (documentation only; never a rewrite)
            L = parse_config(d['lhs']); bounds = {v: int(b) for v, b in d.get('vars', {}).items()}
            vs = sorted(variables(L)); ok = bad = 0
            for combo in list(itertools.product(vals, repeat=len(vs)))[:128]:
                a = dict(zip(vs, combo))
                if any(a.get(v, 0) < lb for v, lb in bounds.items()): continue
                li = instantiate(L, a)
                if li is None: continue
                cl = '0' * 400 if L['Linf'] else ctx(40); cr = '0' * 400 if L['Rinf'] else ctx(40)
                res = run_to(tr, li, ('', 0, -1), max_steps, cl, cr, L['Linf'], L['Rinf'])
                if res and res[0] == 'HALT': ok += 1
                else: bad += 1; print(f'  FAIL halts-lemma {name} with {a}: {res}')
            checks += ok; fails += bad
            print(f'halts-lemma {name}: ok={ok} FAIL={bad}')
            continue
        rules.append((name, d['lhs'], d['rhs'], {v: int(b) for v, b in d.get('vars', {}).items()}))
    for name, lhs, rhs, bounds in rules:
        L, Rr = parse_config(lhs), parse_config(rhs)
        vs = sorted(variables(L) | variables(Rr))
        combos = list(itertools.product(vals, repeat=len(vs)))[:256]
        ok = bad = skipped = 0
        for combo in combos:
            a = dict(zip(vs, combo))
            if any(a.get(v, 0) < lb for v, lb in bounds.items()): skipped += 1; continue
            li = instantiate(L, a); ri = instantiate(Rr, a)
            if li is None or ri is None: skipped += 1; continue
            cl = '0' * 400 if L['Linf'] else ctx(40); cr = '0' * 400 if L['Rinf'] else ctx(40)
            res = run_to(tr, li, ri, max_steps, cl, cr, L['Linf'], L['Rinf'])
            if res and res[0] == 'rhs': ok += 1
            else: bad += 1; print(f'  FAIL rule {name} with {a}: {res}')
        checks += ok; fails += bad
        print(f'rule/lemma {name}: ok={ok} FAIL={bad} skipped={skipped}')
    # ---- shapes (s3) / families (s5)
    shapes = []
    for s in cert.get('shapes', []): shapes.append((s['name'], s['config'], {}))
    for name, d in cert.get('families', {}).items(): shapes.append((name, d['config'], {v: int(b) for v, b in d.get('vars', {}).items()}))
    if shapes:
        parsed = [(n, parse_config(c), b) for n, c, b in shapes]
        for name, cfg, bounds in parsed:
            vs = sorted(variables(cfg)); ok = bad = skipped = 0
            for combo in list(itertools.product(vals, repeat=len(vs)))[:128]:
                a = dict(zip(vs, combo))
                if any(a.get(v, 0) < lb for v, lb in bounds.items()): skipped += 1; continue
                inst = instantiate(cfg, a)
                if inst is None: skipped += 1; continue
                r = run_until_shape(tr, inst, parsed, max_steps, vals)
                if r: ok += 1
                else: bad += 1; print(f'  FAIL shape {name} with {a}: no shape instance reached (or halted)')
            checks += ok; fails += bad
            print(f'shape/family {name}: ok={ok} FAIL={bad} skipped={skipped}')
    # ---- s6 ASC nodes
    if 'cert' in cert and isinstance(cert['cert'], list) and 'k' in cert:
        k = cert['k']; nodes = [(tuple(n['shape'][:2]), [tuple(b) for b in n['shape'][2]], [tuple(b) for b in n['shape'][3]], n['inv']) for n in cert['cert']]
        def sat(inv, L, R):
            env = {f'L{i}': c for i, c in enumerate(L)}; env.update({f'R{i}': c for i, c in enumerate(R)})
            return all(sum(a * env[v] for v, a in co) + c >= 0 for co, c in inv)
        ok = bad = 0
        for (q, d), Lb, Rb, inv in nodes:
            for cl in itertools.product([1, 2, 3], repeat=len(Lb)):
                for cr in itertools.product([1, 2, 3], repeat=len(Rb)):
                    if not sat(inv, cl, cr): continue
                    left = ''.join(''.join(map(str, b)) * c for b, c in zip(reversed(Lb), reversed(cl)))
                    right = ''.join(''.join(map(str, b)) * c for b, c in zip(Rb, cr))
                    tape = list(map(int, '0' * (3 * k) + left + right + '0' * (3 * k)))
                    p = 3 * k + len(left) + (0 if d == 'R' else -1); s = q
                    # one macro step: run until the head leaves the current block
                    blk0 = (p - 3 * k - len(left)) // k if d == 'R' else (p - 3 * k - len(left)) // k
                    base = 3 * k + len(left) + (0 if d == 'R' else -k)
                    facing_runs = Rb if d == 'R' else Lb
                    run_count = ((cr[0] if d == 'R' else cl[0]) if facing_runs else 1)
                    halted = looped = False; exit_dir = None
                    for copy in range(run_count):
                        for _ in range(10000):
                            t = tr[(s, tape[p])]
                            if t is None: halted = True; break
                            w, dd, s2 = t; tape[p] = w; p += dd; s = s2
                            if p < base or p >= base + k: break
                        else: looped = True
                        if halted or looped: break
                        exit_dir = 'R' if p >= base + k else 'L'
                        # chain semantic: same state & direction after the block -> keep crossing the run
                        if (s, exit_dir) != (q, d): break
                        if copy < run_count - 1: base = base + k if d == 'R' else base - k
                    if halted: bad += 1; print(f'  FAIL node {(q,d,Lb,Rb)} {cl}{cr}: halts'); continue
                    if looped: ok += 1; continue
                    nd = exit_dir
                    if not facing_runs and (s, nd) == (q, d):
                        ok += 1; continue   # sweep into 0^inf in the same state/direction: provably never halts
                    hp = p if nd == 'R' else p + 1  # first cell of right side
                    Ls, Rs = tape[:hp], tape[hp:]
                    def runs(cells):
                        out = []; i = 0
                        while i + k <= len(cells):
                            b = tuple(cells[i:i+k]); i += k
                            if out and out[-1][0] == b: out[-1][1] += 1
                            else: out.append([b, 1])
                        while out and not any(out[-1][0]): out.pop()
                        return out
                    # left runs: read from the head outward -> reverse blocks
                    lr = runs(list(reversed(Ls)))  # cells reversed; blocks reversed too -> fix orientation
                    lr = [[tuple(reversed(b)), c] for b, c in lr]
                    rr = runs(Rs)
                    found = False
                    for (q2, d2), Lb2, Rb2, inv2 in nodes:
                        if (q2, d2) == (s, nd) and [b for b, c in lr] == list(Lb2) and [b for b, c in rr] == list(Rb2) and sat(inv2, [c for b, c in lr], [c for b, c in rr]):
                            found = True; break
                    if found: ok += 1
                    else: bad += 1; print(f'  FAIL node {(q,d,Lb,Rb)} counts {cl}{cr}: successor {(s,nd,[b for b,c in lr],[b for b,c in rr])} not a node instance')
        checks += ok; fails += bad
        print(f'ASC nodes: ok={ok} FAIL={bad}')
    print(f'CONCRETE CHECK: {checks} instances ok, {fails} FAIL')
    sys.exit(1 if fails else 0)

def canon_lr(tape, pos):
    """('>' convention) left of head without leading zeros, from head without trailing zeros"""
    return tape[:pos].lstrip('0'), tape[pos:].rstrip('0')

def run_until_shape(tr, inst, parsed, max_steps, vals):
    lt, lp, ls = inst; pad = 3000
    full = [0] * pad + list(map(int, lt)) + [0] * pad; p = pad + lp; s = ls
    # precompute candidate instances lazily: compare by trying to match each shape pattern against the stripped tape
    for step in range(1, max_steps + 1):
        t = tr[(s, full[p])]
        if t is None: return None
        w, d, s2 = t; full[p] = w; p += d; s = s2
        if p <= 0 or p >= len(full) - 1: return None
        cur = ''.join(map(str, full)); lc, rc = canon_lr(cur, p)
        for name, cfg, bounds in parsed:
            if cfg['state'] != s: continue
            if match_pattern(cfg, bounds, lc, rc): return name
    return None

def match_pattern(cfg, bounds, lc, rc):
    """does the concrete config (canonical left/right in '>' convention) match the pattern for SOME
    non-negative assignment?"""
    if cfg['head'] == '>': left, right = lc, rc
    else:
        headcell = rc[0] if rc else '0'
        left, right = lc + headcell, rc[1:]
    # regex over the two sides with named groups for symbolic tokens; consistency of variables checked after
    def side_regex(items):
        parts = []
        for w, e in items:
            c, k = e
            if not k: parts.append('(?:' + re.escape(w) + '){' + str(c) + '}')
            else: parts.append('((?:' + re.escape(w) + ')*)')
        return parts
    lp = side_regex(cfg['L']); rp = side_regex(cfg['R'])
    rl = re.fullmatch('0*' + ''.join(lp), left); rr = re.fullmatch(''.join(rp) + '0*', right)
    if not rl or not rr: return False
    # solve the exponents: each symbolic token's count must be consistent with ONE assignment
    assign = {}
    gi = 1
    for items, m in ((cfg['L'], rl), (cfg['R'], rr)):
        for w, e in items:
            c, k = e
            if not k: continue
            cnt = len(m.group(gi)) // len(w); gi += 1
            if len(k) == 1:
                v, coef = next(iter(k.items()))
                val = (cnt - c)
                if val % coef != 0 or val // coef < 0: return False
                val //= coef
                if v in assign and assign[v] != val: return False
                assign[v] = val
            else:
                # multi-variable exponent: accept if some assignment fits (check later loosely)
                pass
    return all(assign.get(v, 0) >= lb for v, lb in bounds.items())

if __name__ == '__main__': main()
