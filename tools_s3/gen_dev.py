"""s3-counters: random 6-state machines for prover development and soundness testing.
nonhalt-ish: no halt within 2M steps and tape width >= 30 (not small cyclers).  halting: halts in 50..2M steps."""
import random, subprocess, sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
def rand_machine(rnd, nstates=6):
    parts = []
    halt = (rnd.randrange(nstates), rnd.randrange(2))
    for s in range(nstates):
        p = ''
        for b in range(2):
            if (s, b) == halt: p += '---'
            else: p += '%d%s%s' % (rnd.randrange(2), rnd.choice('LR'), 'ABCDEF'[rnd.randrange(nstates)])
        parts.append(p)
    if parts[0][:3] == '---': return None
    return '_'.join(parts)
if __name__ == '__main__':
    rnd = random.Random(int(sys.argv[1])); want = int(sys.argv[2]); kind = sys.argv[3]
    got = 0
    while got < want:
        m = rand_machine(rnd)
        if m is None: continue
        r = subprocess.run([os.path.join(HERE, 'tmsim'), m, '2000000', '0'], capture_output=True, text=True).stdout.split()
        if kind == 'halt' and r[0] == 'HALT' and int(r[1]) >= 50:
            print('h%d' % got, m); got += 1
        w = int(r[2].split('=')[1]) if r[0] == 'RUN' else 0
        if kind == 'run' and r[0] == 'RUN' and w >= 30 and (len(sys.argv) < 5 or w <= int(sys.argv[4])):
            print('r%d' % got, m); got += 1
