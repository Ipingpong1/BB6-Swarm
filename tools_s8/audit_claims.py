#!/usr/bin/env python3
"""audit_claims.py — s8 referee: pull every results/*.jsonl from every origin/swarm/* branch, and for
each claim: check the machine is on the holdout list, extract the certificate + checker from THAT
branch into a scratch dir, run the checker, and (for NONHALT) run the generic fuzz (cutoff + swap).
Prints a markdown leaderboard table and writes it to analysis/leaderboard.md.
Usage: python3 tools_s8/audit_claims.py [--no-fuzz] [--scratch DIR]
"""
import subprocess, json, os, sys, re, shutil, tempfile

def sh(cmd, **kw):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, **kw)

def git_show(branch, path):
    r = sh(f"git show {branch}:{path}")
    return r.stdout if r.returncode == 0 else None

def main():
    nofuzz = '--no-fuzz' in sys.argv
    scratch = sys.argv[sys.argv.index('--scratch') + 1] if '--scratch' in sys.argv else tempfile.mkdtemp(prefix='s8audit_')
    holdout = set(l.split()[1] for l in open('holdout.txt') if l.strip())
    sh('git fetch origin --prune')
    branches = [b.strip() for b in sh("git for-each-ref --format='%(refname:short)' refs/remotes/origin/ | grep '^origin/swarm/'").stdout.split()]
    rows = []
    for b in branches:
        files = [f for f in sh(f'git ls-tree -r --name-only {b}').stdout.split() if re.match(r'results/.*\.jsonl$', f)]
        for f in files:
            txt = git_show(b, f) or ''
            for ln, line in enumerate(txt.splitlines(), 1):
                line = line.strip()
                if not line or line.startswith('#'): continue
                try: j = json.loads(line)
                except Exception: rows.append((b, f, ln, '?', 'UNPARSEABLE', '', '', 'bad json')); continue
                m = j.get('machine', '?'); claim = str(j.get('claim', '?')); method = j.get('method', '')
                cert = j.get('certificate', ''); checker = j.get('checker', '')
                problems = []
                if m not in holdout: problems.append('machine NOT on holdout list')
                verdict = 'UNVERIFIED'
                # export the branch's tool dirs + certificate into scratch
                bdir = os.path.join(scratch, b.replace('/', '_')); os.makedirs(bdir, exist_ok=True)
                if not os.path.exists(os.path.join(bdir, '.exported')):
                    sh(f'git archive {b} | tar -x -C {bdir}'); open(os.path.join(bdir, '.exported'), 'w').close()
                certpath = None
                if isinstance(cert, str) and cert and os.path.exists(os.path.join(bdir, cert)): certpath = os.path.join(bdir, cert)
                elif isinstance(cert, (dict, list)):
                    certpath = os.path.join(bdir, f'inline_cert_{ln}.json'); json.dump(cert, open(certpath, 'w'))
                else: problems.append(f'certificate not found: {cert!r}')
                if checker and os.path.exists(os.path.join(bdir, checker)) and certpath:
                    r = sh(f'cd {bdir} && timeout 600 python3 {checker} {os.path.relpath(certpath, bdir)}')
                    out = (r.stdout + r.stderr).strip().splitlines()
                    last = out[-1] if out else ''
                    tail = '\n'.join(out[-3:])
                    fmt = ''
                    try: fmt = str(json.load(open(certpath)).get('format', '')) if certpath.endswith('.json') else ''
                    except Exception: pass
                    lower_bound = fmt.startswith('ctl-lb') or fmt.startswith('ctl-fool') or 'no closed language' in tail or 'NO-HALT-BEFORE' in tail
                    if lower_bound: problems.append('certificate is a lower-bound/impossibility certificate, not a proof of the claim')
                    ok = (not lower_bound) and r.returncode == 0 and re.search(r'\bVALID\b|\bACCEPT\b|\bverified\b|^OK\b|RESULT NONHALT\b|RESULT HALT\b', tail, re.M) is not None and not re.search(r'INVALID|FAIL|REJECT|UNDECIDED|NO-HALT-BEFORE', tail)
                    verdict = 'checker-accepts' if ok else 'checker-REJECTS'
                    if not ok: problems.append('checker output: ' + last[:120])
                    if ok and claim.upper() == 'NONHALT' and not nofuzz and certpath.endswith('.json'):
                        fr = sh(f'cd {bdir} && python3 {os.path.abspath("tools_s8/fuzz_checker.py")} "python3 {checker}" {os.path.relpath(certpath, bdir)} --valid-regex "VALID|ACCEPT|verified|^OK|RESULT NONHALT"')
                        mline = [l for l in fr.stdout.splitlines() if l.startswith('MUST-tests failed')]
                        if mline and mline[0].endswith(' 0'): verdict += ', fuzz-ok'
                        else: verdict += ', FUZZ-FAIL'; problems.append('fuzz: ' + (mline[0] if mline else fr.stdout[-200:]))
                elif checker: problems.append(f'checker not found: {checker}')
                else: problems.append('no checker given')
                # HALT claims: direct re-simulation up to 1e8
                if claim.upper() == 'HALT':
                    r = sh(f'tools_s8/bbsim sim {m} 100000000')
                    if r.stdout.startswith('HALT'): verdict += '; s8 direct sim: ' + r.stdout.split()[1] + ' steps'
                    else:
                        got = None
                        for kk in (2, 3, 4, 5, 6, 8):
                            r2 = sh(f'timeout 300 tools_s8/macrosim {m} {kk} 200000000')
                            if r2.stdout.startswith('HALT'): got = r2.stdout.split()[1] + f' steps (macrosim k={kk})'; break
                        if got: verdict += '; s8 macrosim: ' + got
                        else: problems.append('not reproduced by s8 direct sim (1e8) nor macrosim (2e8 macro steps, k=2..8): needs checked acceleration')
                rows.append((b, f, ln, m, claim, method, verdict, '; '.join(problems)))
    hdr = '| branch | file:line | machine | claim | method | referee verdict | problems |\n|---|---|---|---|---|---|---|\n'
    body = ''.join(f'| {b} | {f}:{ln} | `{m}` | {c} | {me} | {v} | {p} |\n' for b, f, ln, m, c, me, v, p in rows)
    table = hdr + (body or '| (no claims on any branch) | | | | | | |\n')
    open('analysis/leaderboard.md', 'w').write('# Swarm leaderboard (generated by tools_s8/audit_claims.py)\n\n' + table)
    print(table)

if __name__ == '__main__': main()
