"""soundtest.py: randomized soundness test of symcheck.py.
Random n-state machines that HALT between hmin and hmax steps; certificates guessed by autofam.py
from a prefix of the run; symcheck must reject all of them.  Also reports how many random
non-halting-looking machines get a verified certificate (completeness, informational).
usage: python3 soundtest.py <seed> <count> [states]"""
import sys, random, os, io, contextlib, signal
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

class _TO(Exception): pass
def _alarm(*a): raise _TO()
signal.signal(signal.SIGALRM, _alarm)

def try_cert(cert):
    buf = io.StringIO()
    signal.alarm(5)
    try:
        with contextlib.redirect_stdout(buf):
            symcheck.check(cert)
        return True
    except symcheck.CheckError:
        return False
    except (RecursionError, _TO):
        return False
    finally:
        signal.alarm(0)

HMIN = 15
CHAMPS = ["1RB1LB_1LA0LC_1RZ1LD_1RD0RA", "1RB1LC_1RC1RB_1RD0LE_1LA1LD_1RZ0LA"]

def main():
    seed, count = int(sys.argv[1]), int(sys.argv[2]); n = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    rng = random.Random(seed)
    tested = violations = 0; accepted_nonhalt = 0; tried_nonhalt = 0
    while tested < count:
        m = rand_machine(rng, n)
        if rng.random() < 0.3:   # mutate a champion: change one non-halting transition at random
            c = rng.choice(CHAMPS).split('_'); s_ = rng.randrange(len(c)); r_ = rng.randrange(2)
            if c[s_][3*r_+2] not in 'Z-':
                c[s_] = c[s_][:3*r_] + '%d%s%s' % (rng.randrange(2), rng.choice('LR'), chr(65 + rng.randrange(len(c)))) + c[s_][3*r_+3:]
            m = '_'.join(c)
        ht = halt_time(m, 20000)
        if ht is not None and ht >= HMIN:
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

if __name__ == "__main__":
    main()
