"""Run a machine with given (k, off) and export a certificate JSON."""
import sys, json, time, accel
m, k, off, tl, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
tm = accel.parse_tm(m)
sim = accel.sim_from_direct(tm, k, off, 20000)
sim.run(time_limit=tl)
print('status', sim.status, 'steps', accel.numstr(sim.steps), 'rules', len(sim.rule_list))
cert = accel.export_cert(sim, m, k, off, 20000)
json.dump(cert, open(out, 'w'), indent=1)
