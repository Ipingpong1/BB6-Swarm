#!/usr/bin/env python3
"""fuzz_checker.py — generic loophole fuzz for any JSON certificate checker with a "machine" field.

Usage: python3 tools_s8/fuzz_checker.py "<checker command, cert path appended>" cert.json [--valid-regex REGEX]
The checker is run on variants of the certificate; its stdout is matched against REGEX (default
'\\bVALID\\b|\\bACCEPT\\b') and exit status 0 to decide "accepted".
Tests (a sound checker MUST pass 1-3):
  1. original certificate -> accepted (otherwise nothing to fuzz)
  2. CUTOFF: for every transition the machine actually USES (found by simulation, 1e6 steps),
     replace it by '---' -> must be REJECTED (that configuration is reachable, hence in the certified
     set, hence a halting configuration would be certified).
  3. SWAP: machine replaced by BB(5) champion and by 3 strong-set halters -> must be rejected.
  4. MUTATE (informational): each single transition change -> report how many are still accepted.
  5. EMPTY (informational): certificate with its main set emptied (keys: accept/nfa/...) -> should reject.
Exit 1 if any MUST test fails.
"""
import sys, json, subprocess, re, copy, os

def run(cmd, cert, rx):
    p = '/tmp/fuzz_cert_%d.json' % os.getpid()
    json.dump(cert, open(p, 'w'))
    r = subprocess.run(cmd + ' ' + p, shell=True, capture_output=True, text=True)
    out = r.stdout + r.stderr
    return (r.returncode == 0 and re.search(rx, out) is not None), out.strip().splitlines()[-1:] 

def used_transitions(m, T=1000000):
    r = subprocess.run(['tools_s8/bbsim', 'firstuse', m, str(T)], capture_output=True, text=True).stdout
    used = []
    for line in r.splitlines()[1:]:
        t = line.split(); 
        if int(t[1].split('=')[1]) >= 0: used.append(t[0])
    return used

def set_tr(m, name, new):
    parts = m.split('_'); i = ord(name[0]) - 65; b = int(name[1])
    p = parts[i]; parts[i] = p[:3*b] + new + p[3*b+3:]
    return '_'.join(parts)

def main():
    cmd, path = sys.argv[1], sys.argv[2]
    rx = r'\bVALID\b|\bACCEPT\b'
    if '--valid-regex' in sys.argv: rx = sys.argv[sys.argv.index('--valid-regex') + 1]
    cert = json.load(open(path)); m = cert['machine']
    fails = 0
    ok, out = run(cmd, cert, rx); print('1. original:', 'accepted' if ok else 'REJECTED', out)
    if not ok: print('nothing to fuzz'); sys.exit(1)
    used = used_transitions(m)
    print('2. cutoff test on used transitions:', ' '.join(used))
    for u in used:
        if m.split('_')[ord(u[0])-65][3*int(u[1]):3*int(u[1])+3] == '---': continue
        c = copy.deepcopy(cert); c['machine'] = set_tr(m, u, '---')
        ok, out = run(cmd, c, rx)
        print(f'   {u}->--- : {"ACCEPTED  <-- SOUNDNESS BUG" if ok else "rejected"}')
        fails += ok
    swaps = ['1RB1LC_1RC1RB_1RD0LE_1LA1LD_---0LA_------']
    try:
        for line in open('analysis/soundset_strong.txt'):
            if line.startswith('#'): continue
            swaps.append(line.split()[0])
            if len(swaps) >= 4: break
    except FileNotFoundError: pass
    print('3. swap-machine test:')
    for sm in swaps:
        c = copy.deepcopy(cert); c['machine'] = sm
        ok, out = run(cmd, c, rx)
        print(f'   {sm}: {"ACCEPTED  <-- SOUNDNESS BUG" if ok else "rejected"}'); fails += ok
    print('4. single-transition mutations (informational):')
    acc = tot = 0
    for i, p in enumerate(m.split('_')):
        for b in (0, 1):
            cur = p[3*b:3*b+3]
            for w in '01':
                for d in 'LR':
                    for s in [chr(65+j) for j in range(len(m.split('_')))]:
                        new = w + d + s
                        if new == cur: continue
                        c = copy.deepcopy(cert); c['machine'] = set_tr(m, chr(65+i)+str(b), new)
                        ok, _ = run(cmd, c, rx); acc += ok; tot += 1
                        if ok and '--list-mutants' in sys.argv: print('   ACCEPTED-MUTANT', c['machine'])
    print(f'   accepted {acc}/{tot} mutated machines (each accepted one is a NONHALT claim for that machine; spot-check them)')
    print('5. emptied certificate (informational):')
    for key in ('accept', 'nfa', 'left', 'right', 'invariant', 'rules', 'language', 'states'):
        if key in cert:
            c = copy.deepcopy(cert); c[key] = [] if isinstance(cert[key], list) else {}
            ok, out = run(cmd, c, rx); print(f'   {key}=empty: {"ACCEPTED  <-- suspicious" if ok else "rejected"}')
    print('MUST-tests failed:', fails)
    sys.exit(1 if fails else 0)

if __name__ == '__main__': main()
