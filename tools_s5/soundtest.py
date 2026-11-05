"""soundtest.py: randomized soundness test of symcheck.py.
Random n-state machines that HALT between hmin and hmax steps; certificates guessed by autofam.py
from a prefix of the run; symcheck must reject all of them.  Also reports how many random
non-halting-looking machines get a verified certificate (completeness, informational).
usage: python3 soundtest.py <seed> <count> [states]"""
import sys, random, os, io, contextlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import symcheck, autofam

def rand_machine(rng, n):
    rows = []
    halt = (rng.randrange(n), rng.randrange(2))
    for s in range(n):
        row = ''
        for r in range(2):
            if (s, r) == halt: row += '---'
            else: row += '%d%s%s' % (rng.randrange(2), rng.choice('LR'), chr(65 + rng.randrange(n)))
        rows.append(row)
    return '_'.join(rows)

def halt_time(m, limit):
    T = autofam.parse(m); tape = {}; pos = 0; st = 0
    for t in range(limit):
        tr = T[(st, tape.get(pos, 0))]
        if tr is None: return t
        b, d, ns = tr; tape[pos] = b; pos += d; st = ns
    return None

def try_cert(cert):
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            symcheck.check(cert)
        return True
    except symcheck.CheckError:
        return False
    except RecursionError:
        return False

def main():
    seed, count = int(sys.argv[1]), int(sys.argv[2]); n = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    rng = random.Random(seed)
    tested = violations = 0; accepted_nonhalt = 0; tried_nonhalt = 0
    while tested < count:
        m = rand_machine(rng, n)
        ht = halt_time(m, 20000)
        if ht is not None and ht >= 40:
            sys.stdout.flush()
            for frac in (0.3, 0.6, 0.9, 0.99):
                cert = autofam.guess(m, max(1, int(ht * frac)), rng.choice([1, 2, 3]), rng.choice([20, 60, 200]))
                if 'families' not in cert or not cert['families']: continue
                cert['budget'] = 1500
                tested += 1
                ok = try_cert(cert)
                if ok:
                    violations += 1
                    print('SOUNDNESS VIOLATION', m, 'halts at', ht, cert)
                print('tested', tested, m, 'halts@%d' % ht, 'frac', frac, 'accepted' if ok else 'rejected', flush=True)
        elif ht is None and tried_nonhalt < count // 2:
            tried_nonhalt += 1
            cert = autofam.guess(m, 3000, 2, 60)
            if cert.get('families'):
                cert['budget'] = 1500
                if try_cert(cert): accepted_nonhalt += 1
    print('seed %d states %d' % (seed, n))
    print('halting-machine certificates tested: %d, wrongly accepted: %d' % (tested, violations))
    print('non-halting(?) machines tried: %d, certificates verified: %d' % (tried_nonhalt, accepted_nonhalt))

main()
