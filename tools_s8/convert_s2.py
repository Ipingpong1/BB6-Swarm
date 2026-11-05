#!/usr/bin/env python3
"""convert_s2.py — convert an s2 'ctl-macro-v1' certificate into the s8 ctl_check.py NFA format.

The macro certificate's configuration set C contains only block-boundary configurations. We emit the
cell-level language of C' = C ∪ {all configurations passed through inside one macro step}, which is
closed under the single TM step iff C is closed under the macro step (and contains no halting
configuration iff no accepted head symbol halts inside its block). Head letter convention of
ctl_check.py: state letter written immediately LEFT of the head cell.
Usage: python3 tools_s8/convert_s2.py cert.json > s8cert.json      (prints start_steps too)
Check with: python3 tools_s8/ctl_check.py --start-steps <T0> s8cert.json
"""
import sys, json

def parse_machine(text):
    groups = text.strip().split('_'); delta = {}
    for q, g in enumerate(groups):
        for b in range(2):
            t = g[3*b:3*b+3]
            if t == '---' or t[2] in 'ZH' or not (0 <= ord(t[2]) - 65 < len(groups)): delta[(q, b)] = None
            else: delta[(q, b)] = (int(t[0]), 1 if t[1] == 'R' else -1, ord(t[2]) - 65)
    return len(groups), delta

def block_bits(a, k): return [(a >> (k - 1 - i)) & 1 for i in range(k)]

def head_words(delta, k, q, side, a):
    """all cell-level head-block words (k cells + state letter before the head cell) visited during
    the macro step, including the entry configuration; [] if the macro step halts (caller rejects)."""
    cells = block_bits(a, k); pos = 0 if side == 0 else k - 1; seen = set(); words = []
    while True:
        key = (q, pos, tuple(cells))
        if key in seen: return words          # LOOP: finite set already collected
        seen.add(key)
        words.append(''.join(map(str, cells[:pos])) + chr(65 + q) + ''.join(map(str, cells[pos:])))
        tr = delta[(q, cells[pos])]
        if tr is None: return None            # HALT inside block
        w, d, nq = tr; cells[pos] = w; pos += d; q = nq
        if pos < 0 or pos >= k: return words

def convert(cert):
    assert cert.get('format') == 'ctl-macro-v1'
    n, delta = parse_machine(cert['machine']); k = int(cert['k']); A = 1 << k
    left, right = cert['left'], cert['right']
    acc = [tuple(int(x) for x in e) for e in cert['accept']]
    trans = []; nid = [0]
    def new():
        nid[0] += 1; return nid[0] - 1
    # left part: cell-level states LS[(s, len, val)]
    LS = {}
    def ls(s, ln, val):
        key = (s, ln, val)
        if key not in LS: LS[key] = new()
        return LS[key]
    for s in range(len(left)):
        for ln in range(k):
            for val in range(1 << ln):
                src = ls(s, ln, val)
                for c in (0, 1):
                    v2 = val * 2 + c
                    if ln + 1 == k: trans.append([src, str(c), ls(left[s][v2], 0, 0)])
                    else: trans.append([src, str(c), ls(s, ln + 1, v2)])
    # right part (reverse DFA): RS[(r, len, val)] where r = required rho of the remaining suffix
    RS = {}
    def rs(r, ln, val):
        key = (r, ln, val)
        if key not in RS: RS[key] = new()
        return RS[key]
    rev = {}
    for r2 in range(len(right)):
        for x in range(A): rev.setdefault((right[r2][x], x), []).append(r2)
    for r in range(len(right)):
        for ln in range(k):
            for val in range(1 << ln):
                src = rs(r, ln, val)
                for c in (0, 1):
                    v2 = val * 2 + c
                    if ln + 1 == k:
                        for r2 in rev.get((r, v2), []): trans.append([src, str(c), rs(r2, 0, 0)])
                    else: trans.append([src, str(c), rs(r, ln + 1, v2)])
    accept = [rs(0, 0, 0)]
    # head blocks
    halting = []
    for (s, q, side, a, r) in acc:
        words = head_words(delta, k, q, side, a)
        if words is None: halting.append((s, q, side, a, r)); continue
        src0 = ls(s, 0, 0); dst = rs(r, 0, 0)
        for w in words:
            cur = src0
            for i, ch in enumerate(w):
                nxt = dst if i == len(w) - 1 else new()
                trans.append([cur, ch, nxt]); cur = nxt
    st = cert.get('start', {'steps': 0, 'side': 'L'})
    return {"machine": cert['machine'], "nfa": {"n": nid[0], "start": [ls(0, 0, 0)], "accept": accept, "trans": trans},
            "start_steps": int(st.get('steps', 0)), "converted_from": "s2 ctl-macro-v1", "halting_heads_accepted": halting}

if __name__ == '__main__':
    c = json.load(open(sys.argv[1]))
    out = convert(c)
    print(json.dumps(out))
    if out['halting_heads_accepted']: print('WARNING: accepted halting head symbols:', out['halting_heads_accepted'], file=sys.stderr)
