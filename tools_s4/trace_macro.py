"""Macro trace: run accelerated sim, then record the tape (block symbols + counts) every time the
most-used rule fires. Prints the evolution of small counts (fuel-counter detection)."""
import sys, time, accel, math
m, k, off = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
warm, tl = float(sys.argv[4]), float(sys.argv[5])
tm = accel.parse_tm(m)
sim = accel.sim_from_direct(tm, k, off, 20000)
sim.run(time_limit=warm)
if not sim.rule_list:
    print('no rules'); sys.exit()
top = max(sim.rule_list, key=lambda r: r.uses)
print('anchor rule:', top.describe(sim.mac))
orig = sim.apply_concrete
events = []
def mag(c):
    if c == accel.INF: return 'inf'
    if c < 10**6: return c
    return 'e%d' % int(c.bit_length() * 0.30103)
def wrap(rule, env):
    if rule is top:
        lf = [(sim.mac.sym_str(b[0]), mag(b[1])) for b in sim.left[1:]]
        rt = [(sim.mac.sym_str(b[0]), mag(b[1])) for b in reversed(sim.right[1:])]
        events.append((sim.loops, accel.numstr(sim.steps), lf, rt))
    return orig(rule, env)
sim.apply_concrete = wrap
sim.run(time_limit=tl)
print('status', sim.status, 'steps', accel.numstr(sim.steps), 'events', len(events))
def show(e):
    lp, st, lf, rt = e
    s = ' '.join('%s^%s' % b for b in lf) + ' | ' + ' '.join('%s^%s' % b for b in rt)
    return '%d %s : %s' % (lp, st, s[:400])
for e in events[:6]: print(show(e))
print('...')
step = max(1, len(events) // 12)
for e in events[6::step]: print(show(e))
for e in events[-4:]: print(show(e))
