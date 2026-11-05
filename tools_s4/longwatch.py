"""Long accelerated run of one machine; prints the tape (counts abbreviated) every `every` seconds;
exports a certificate if it stops."""
import sys, time, json, accel
m, k, off, total, every, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5]), sys.argv[6]
tm = accel.parse_tm(m)
sim = accel.sim_from_direct(tm, k, off, 20000)
t0 = time.time()
while sim.status == 'RUNNING' and time.time() - t0 < total:
    sim.run(time_limit=every)
    print('%6.0fs loops %d steps %s | %s' % (time.time() - t0, sim.loops, accel.numstr(sim.steps), sim.tape_str(30)[:600]), flush=True)
print('FINAL', sim.status, accel.numstr(sim.steps), flush=True)
for r in sim.rule_list: print(r.describe(sim.mac)[:400], 'uses', r.uses)
if sim.status != 'RUNNING':
    json.dump(accel.export_cert(sim, m, k, off, 20000), open(out, 'w'))
    print('cert written', out)
