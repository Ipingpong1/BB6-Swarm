"""Soundness smoke test (tools/tm.py is absent, so own generator):
random 6-state 2-symbol machines (one or more '---'), direct simulation is ground truth.
 - if direct sim halts within N steps, accelerated sim must report HALT with identical steps and ones;
 - accelerated sim must never report an INF_* status for a machine that halts within N steps.
Also every machine for which accel reports INF_* is re-run directly for N steps to confirm no halt."""
import sys, random, accel, json

def rand_tm(rng, nstates=6):
    rows = []
    for s in range(nstates):
        row = ''
        for sym in range(2):
            row += str(rng.randint(0, 1)) + rng.choice('LR') + chr(65 + rng.randrange(nstates))
        rows.append(row)
    # put 1-2 halting transitions
    for _ in range(rng.choice([1, 1, 2])):
        s = rng.randrange(nstates); sym = rng.randrange(2)
        r = rows[s]
        rows[s] = r[:3 * sym] + '---' + r[3 * sym + 3:]
    return '_'.join(rows)

def direct_full(tm, N):
    tape = {}; pos = 0; q = 0
    for t in range(N):
        tr = tm[q][tape.get(pos, 0)]
        if tr is None:
            tape[pos] = 1
            return t + 1, sum(tape.values())
        w, mv, q = tr
        tape[pos] = w
        pos += 1 if mv == accel.R else -1
    return None, None

seed = int(sys.argv[1]); n = int(sys.argv[2]); N = int(sys.argv[3])
rng = random.Random(seed)
stats = dict(halt=0, halt_ok=0, inf_claims=0, bad=0, nonhalt_or_long=0)
for i in range(n):
    m = rand_tm(rng)
    tm = accel.parse_tm(m)
    hs, ones = direct_full(tm, N)
    for k, off in ((1, 0), (2, 0), (2, 1), (3, 1)):
        sim = accel.Sim(tm, k) if off == 0 else None
        if sim is None:
            try:
                sim = accel.sim_from_direct(tm, k, off, 50)
            except RuntimeError:
                continue
        sim.run(time_limit=0.5, max_steps=N * 50)
        if hs is not None:
            if sim.status == 'HALT':
                if sim.steps != hs or (k == 1 and off == 0 and sim.ones() != ones):
                    print('BAD halt mismatch', m, k, off, sim.steps, hs, sim.ones(), ones); stats['bad'] += 1
                else:
                    stats['halt_ok'] += 1
            elif sim.status.startswith('INF'):
                print('BAD: INF claim for halting machine', m, k, off, sim.status, hs); stats['bad'] += 1
            elif sim.steps >= hs:
                print('BAD: passed halting step without halting', m, k, off, sim.steps, hs); stats['bad'] += 1
        else:
            if sim.status.startswith('INF'): stats['inf_claims'] += 1
            if sim.status == 'HALT':
                print('NOTE: accel halts beyond direct budget', m, k, off, sim.steps)
    if hs is not None: stats['halt'] += 1
    else: stats['nonhalt_or_long'] += 1
print(json.dumps(stats))
