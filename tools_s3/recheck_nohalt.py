import sys, subprocess, os
HERE = os.path.dirname(os.path.abspath(__file__))
for l in open(sys.argv[1]):
    p = l.rstrip('\n').split('\t')
    if p[2] != 'NOHALT': continue
    key = p[3].split(' [seen')[0]
    r = subprocess.run([os.path.join(HERE, 'cfammap'), p[1], key, '3', '40', '100000000'], capture_output=True, text=True, timeout=3000)
    halts = [l.split()[0] for l in r.stdout.splitlines() if ' HALT ' in l]
    lim = [l.split()[0] for l in r.stdout.splitlines() if ' LIMIT ' in l]
    print('%s\t%s\thalts=%s\tlimit=%d' % (p[0], key, ','.join(halts), len(lim)), flush=True)
