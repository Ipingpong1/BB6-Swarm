"""127123 phase tracker on the k=2 macro simulation: at every loop where the head is at the left end
of the tape (left stack = blank) and moving right, decode the right side at cell level; report
configurations  $ S> (01)^n 1^m $  (s5's 'record' configurations; n=2 starts a phase) and  $ S> 1^M $."""
import sys, time, accel
m = '1RB0RE_1LC0RA_1RF0RD_---1LE_0LB1LE_1LE1RC'
k, off, tl = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3])
tm = accel.parse_tm(m)
sim = accel.sim_from_direct(tm, k, off, 20000) if k > 1 else accel.Sim(tm, 1)
seen = []
def in_H(M):
    J = 0
    while True:
        v = 2 ** (J + 3) - 2 * J - 6
        if v == M: return J
        if v > M: return None
        J += 1
def cells_summary():
    # right stack nearest first -> list of (word, count) at cell level
    out = []
    for b in reversed(sim.right[1:]):
        w = sim.mac.sym_str(b[0])
        out.append((w, b[1]))
    # flatten into runs of words: try to parse as (01)^n 1^m with optional blank prefix inside first block
    s = []
    for w, c in out:
        if w == '11': s.append(('1', 2 * c))
        elif w == '01' or w == '10' or w == '00': s.append((w, c))
        else: return None
    return s
last = [None]
def check():
    if sim.d != accel.R or len(sim.left) != 1: return
    s = cells_summary()
    if s is None: return
    # normalise to cell runs
    cells = []
    for w, c in s:
        if w == '1': cells.append(('1', c))
        else:
            # word power (w)^c ; represent as ('01'*c) via pattern
            cells.append((w, c))
    key = (sim.q, tuple((w, c if c < 10**6 else ('big', c.bit_length())) for w, c in cells[:3]))
    if key == last[0]: return
    last[0] = key
    seen.append((sim.steps, sim.q, cells[:4]))
def step():
    r = orig_step(); check(); return r
orig_step = sim.step
oa = sim.apply_concrete
def ap(rule, env):
    r = oa(rule, env); check(); return r
og = sim.gapply
def ga(g, env):
    r = og(g, env); check(); return r
sim.step = step; sim.apply_concrete = ap; sim.gapply = ga
t0 = time.time()
sim.run(time_limit=tl)
print('FINAL', sim.status, accel.numstr(sim.steps), 'left-edge configs', len(seen), 'time', round(time.time() - t0))
def fmt(c):
    return ' '.join('%s^%s' % (w, accel.numstr(n) if isinstance(n, int) else n) for w, n in c)
for st, q, c in seen[:60]:
    print(accel.numstr(st), chr(65 + q), fmt(c))
print('...')
for st, q, c in seen[-30:]:
    print(accel.numstr(st), chr(65 + q), fmt(c))
