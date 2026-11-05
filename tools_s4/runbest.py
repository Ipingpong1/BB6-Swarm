import sys, time, accel, math
m = sys.argv[1]; tl = float(sys.argv[2])
tm = accel.parse_tm(m)
cands, st = accel.find_blocks(tm, 200000, 12, 4)
cl = [(k, o) for k, o, s in cands]
if (1, 0) not in cl: cl.append((1, 0))
best = None
for k, o in cl:
    sim = accel.sim_from_direct(tm, k, o, 20000)
    sim.run(time_limit=1.5)
    d = len(str(sim.steps)) if sim.steps < 10**5000 else int(sim.steps.bit_length()*0.30103)
    print('race', k, o, sim.status, d, flush=True)
    if sim.status != 'RUNNING': best = (k, o, sim); break
    if best is None or sim.steps > best[2].steps: best = (k, o, sim)
k, o, sim = best
t0 = time.time()
if sim.status == 'RUNNING': sim.run(time_limit=tl)
s = sim.steps
def sci(n):
    return accel.numstr(n)
print('best k', k, 'off', o, 'status', sim.status, 'steps', sci(s), 'loops', sim.loops, 'rules', len(sim.rule_list), 'maxlvl', max([r.level for r in sim.rule_list], default=0), 'time %.1f' % (time.time() - t0))
if sim.status == 'HALT': print('ones', sci(sim.ones()))
