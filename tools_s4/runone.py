import sys, time, accel
m = sys.argv[1]; k = int(sys.argv[2]); off = int(sys.argv[3]); tl = float(sys.argv[4])
tm = accel.parse_tm(m)
sim = accel.sim_from_direct(tm, k, off, 20000, verbose='-v' in sys.argv)
t0 = time.time()
sim.run(time_limit=tl)
st = sim.steps
print('k', k, 'off', off, 'status', sim.status, 'steps', st if st < 10**30 else '~10^%d' % (len(str(st)) - 1),
      'loops', sim.loops, 'rules', len(sim.rule_list), 'apps', sim.rule_apps, 'failed', sim.failed_proofs, 'time %.1f' % (time.time() - t0))
print(sim.tape_str(40))
for rl in sim.rule_list[:int(sys.argv[5]) if len(sys.argv) > 5 and sys.argv[5] != '-v' else 15]:
    print(rl.describe(sim.mac), 'uses', rl.uses)
