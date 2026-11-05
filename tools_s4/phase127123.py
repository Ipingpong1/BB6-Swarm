"""127123: log phase starts  $ E> 1^M $  (s5-hand-proofs reduction: halts iff some phase start M is in
H = {2^(J+3) - 2J - 6}, modulo an undecoded odd-remainder branch).  We simply run the accelerated
simulator (which would report HALT if the machine halts) and record each phase start M."""
import sys, time, accel
m = '1RB0RE_1LC0RA_1RF0RD_---1LE_0LB1LE_1LE1RC'
tl = float(sys.argv[1])
tm = accel.parse_tm(m)
sim = accel.Sim(tm, 1)
E = 4
seen = []
orig_step = sim.step
def in_H(M):
    for J in range(0, M.bit_length() + 2):
        v = 2 ** (J + 3) - 2 * J - 6
        if v == M: return J
        if v > M: return None
    return None
def check():
    if sim.q == E and sim.d == accel.R and len(sim.left) == 1 and len(sim.right) == 2 and sim.right[1][0] == 1:
        M = sim.right[1][1]
        if not seen or seen[-1][0] != M:
            seen.append((M, sim.steps))
            j = in_H(M)
            print('phase', len(seen), 'M=%s' % accel.numstr(M), 'bits', M.bit_length(), 'steps', accel.numstr(sim.steps), 'IN_H J=%s' % j if j is not None else '', flush=True)
def step():
    r = orig_step(); check(); return r
oa = sim.apply_concrete
def ap(rule, env):
    r = oa(rule, env); check(); return r
og = sim.gapply
def ga(g, env):
    r = og(g, env); check(); return r
sim.step = step; sim.apply_concrete = ap; sim.gapply = ga
t0 = time.time()
sim.run(time_limit=tl)
print('FINAL', sim.status, accel.numstr(sim.steps), 'phases', len(seen), 'time', round(time.time() - t0))
print(sim.tape_str(20))
