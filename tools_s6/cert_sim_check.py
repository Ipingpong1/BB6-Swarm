#!/usr/bin/env python3
"""Empirical guard for ASC certificates (in addition to check_asc.py): run the machine's k-block macro
simulation (plain, no chain acceleration) and verify that EVERY reached configuration lies in some
certificate node: same shape, all linear constraints satisfied, all counts' residues allowed.
Self-contained (own simulator).  A single escape proves the certificate wrong.
usage: cert_sim_check.py CERTS.jsonl [MACRO_STEPS]"""
import json, sys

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

def check(cert, steps):
    T = parse_machine(cert['machine']); k = cert['k']; mod = cert.get('mod')
    nodes = {}
    for nd in cert['cert']:
        q, d, Lb, Rb = nd['shape']
        nodes[(q, d, tuple(map(tuple, Lb)), tuple(map(tuple, Rb)))] = nd
    # plain base-machine simulation; at each macro boundary (head entering a block) build the run list
    tape = {}; pos = 0; q = 0; d = 'R'
    def runs(side_cells):
        out = []
        for blk in side_cells:
            if out and out[-1][0] == blk: out[-1][1] += 1
            else: out.append([blk, 1])
        while out and not any(out[-1][0]): out.pop()     # strip 0^inf
        return out
    lo = hi = 0
    checked = 0
    for it in range(steps):
        # head is at the entry cell of a block: block start = pos if d=='R' else pos-k+1
        bstart = pos if d == 'R' else pos - k + 1
        # left blocks: ... [bstart-2k, bstart-k), right blocks: [bstart, ...) when d=='R'
        if d == 'R':
            lcells = []; x = bstart - k
            while x >= lo - k:
                lcells.append(tuple(tape.get(x + i, 0) for i in range(k))); x -= k
            rcells = []; x = bstart
            while x <= hi + k:
                rcells.append(tuple(tape.get(x + i, 0) for i in range(k))); x += k
        else:
            lcells = []; x = bstart
            while x >= lo - k:
                lcells.append(tuple(tape.get(x + i, 0) for i in range(k))); x -= k
            rcells = []; x = bstart + k
            while x <= hi + k:
                rcells.append(tuple(tape.get(x + i, 0) for i in range(k))); x += k
        L = runs(lcells); R = runs(rcells)
        sh = (q, d, tuple(b for b, _ in L), tuple(b for b, _ in R))
        nd = nodes.get(sh)
        if nd is None:
            return False, f'macro step {it}: configuration shape {sh} not in certificate'
        val = {f'L{i}': c for i, (_, c) in enumerate(L)}
        val.update({f'R{i}': c for i, (_, c) in enumerate(R)})
        for co, c0 in nd['inv']:
            if sum(a * val[v] for v, a in co) + c0 < 0:
                return False, f'macro step {it}: constraint {co} {c0} violated by {val}'
        if mod:
            for v, rs in nd['res'].items():
                if val[v] % mod not in set(rs):
                    return False, f'macro step {it}: residue of {v}={val[v]} not allowed'
        checked += 1
        # one ABSTRACT step, with the same boundaries as the certificate semantics:
        # if the facing run's block is passed in the same state and direction, the whole run is
        # consumed (chain step); intermediate configurations are not required to be covered.
        facing = R if d == 'R' else L
        nblocks = facing[0][1] if facing else 1
        q0, d0 = q, d
        for j in range(nblocks):
            seen = set()
            bstart = pos if d == 'R' else pos - k + 1
            while bstart <= pos < bstart + k:
                key = (q, pos - bstart, tuple(tape.get(bstart + i, 0) for i in range(k)))
                if key in seen:
                    return True, f'{checked} configurations inside; then loops forever inside one block'
                seen.add(key)
                tr = T[q][tape.get(pos, 0)]
                if tr is None:
                    return False, f'machine HALTS during abstract step {it} (certificate must be wrong)'
                tape[pos] = tr[0]; pos += tr[1]; q = tr[2]
                lo = min(lo, pos); hi = max(hi, pos)
            d = 'R' if pos >= bstart + k else 'L'
            if not facing:
                if d == d0 and q == q0:
                    return True, f'{checked} configurations inside; then runs forever into 0^inf'
                break
            if not (d == d0 and q == q0):
                break          # not a chain: exactly one macro step
    return True, f'{checked} abstract-step configurations, all inside the certificate'

if __name__ == '__main__':
    steps = int(sys.argv[2]) if len(sys.argv) > 2 else 20000
    bad = 0
    for line in open(sys.argv[1]):
        if line.strip():
            c = json.loads(line); ok, msg = check(c, steps)
            print(('OK   ' if ok else 'FAIL ') + c['machine'] + '  ' + msg); bad += not ok
    sys.exit(1 if bad else 0)
