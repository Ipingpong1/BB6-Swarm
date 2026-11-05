#!/usr/bin/env python3
"""
LOCKED REFERENCE TOOLS FOR THE BB(6) SWARM. AGENTS MUST NOT MODIFY THIS FILE.

Standard bbchallenge machine notation, e.g. for 6 states:
    1RB1LC_1RC1RB_1RD0LE_1LA1LD_1RZ0LA_---1RA
Each state (A, B, C, ...) is separated by '_' and has one 3-char transition per read symbol
(read 0, then read 1): <write symbol><L|R><next state>. '---' = undefined transition (halts
when reached). Next state 'Z' or 'H' also counts as halting.

Commands:
  python3 tools/tm.py parse  <machine>                  # sanity-check a machine string
  python3 tools/tm.py run    <machine> <max_steps>      # simulate from blank tape, state A
  python3 tools/tm.py soundset <n> <out.txt> [seed]     # make n random 6-state machines that
                                                        # provably HALT (by simulation) within 5000 steps
  python3 tools/tm.py soundcheck <decider_output.txt>   # see below

Soundness check: a decider must never claim NON-HALTING for a machine that halts.
Run your decider on a soundset file, write one line per machine:  <machine> <HALT|NONHALT|UNKNOWN>
then `soundcheck` re-simulates every NONHALT claim. Any NONHALT claim on a halting machine = UNSOUND.
"""

import random
import sys

HALT_STATES = {"Z", "H"}


def parse(machine):
    parts = machine.strip().split("_")
    n = len(parts)
    states = [chr(ord("A") + i) for i in range(n)]
    table = {}
    for i, part in enumerate(parts):
        if len(part) % 3 != 0 or len(part) == 0:
            raise ValueError(f"bad state block {part!r}")
        syms = len(part) // 3
        for s in range(syms):
            tr = part[3 * s: 3 * s + 3]
            if tr == "---":
                table[(states[i], s)] = None
                continue
            w, d, nx = tr[0], tr[1], tr[2]
            if not w.isdigit() or d not in "LR" or not (nx in states or nx in HALT_STATES):
                raise ValueError(f"bad transition {tr!r} in state {states[i]}")
            table[(states[i], s)] = (int(w), 1 if d == "R" else -1, nx)
    return table, n


def run(machine, max_steps):
    """Returns ('HALT', steps) or ('RUNNING', max_steps). Blank tape of 0s, start state A."""
    table, _ = parse(machine)
    tape = {}
    pos, state = 0, "A"
    for step in range(max_steps):
        sym = tape.get(pos, 0)
        tr = table.get((state, sym))
        if tr is None:
            return "HALT", step + 1  # the undefined transition is executed as the halting step
        w, d, nx = tr
        tape[pos] = w
        pos += d
        if nx in HALT_STATES:
            return "HALT", step + 1
        state = nx
    return "RUNNING", max_steps


def random_machine(rng, n=6):
    states = [chr(ord("A") + i) for i in range(n)]
    trs = []
    for _ in range(2 * n):
        trs.append(f"{rng.randint(0, 1)}{rng.choice('LR')}{rng.choice(states)}")
    # exactly one undefined transition, not the start transition
    trs[rng.randint(1, 2 * n - 1)] = "---"
    return "_".join(trs[2 * i] + trs[2 * i + 1] for i in range(n))


def soundset(count, out, seed=0):
    rng = random.Random(seed)
    found = []
    tries = 0
    while len(found) < count:
        tries += 1
        m = random_machine(rng)
        status, steps = run(m, 5_000)  # cheap first pass; most random halters halt fast
        if status == "HALT" and steps >= 12:  # skip the most trivial instant halters
            found.append((m, steps))
    with open(out, "w") as f:
        for m, steps in found:
            f.write(f"{m}\n")
    print(f"wrote {count} halting machines to {out} (from {tries} random tries); "
          f"max halting time {max(s for _, s in found)} steps")


def soundcheck(path):
    bad = 0
    nonhalt_claims = 0
    for line in open(path):
        line = line.strip()
        if not line:
            continue
        m, claim = line.split()[:2]
        if claim == "NONHALT":
            nonhalt_claims += 1
            status, steps = run(m, 10_000_000)
            if status == "HALT":
                bad += 1
                print(f"UNSOUND: {m} claimed NONHALT but halts at step {steps}")
    print(f"{nonhalt_claims} NONHALT claims checked, {bad} unsound")
    print("RESULT:", "UNSOUND" if bad else "no soundness violations found (not a proof of soundness)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "parse":
        t, n = parse(sys.argv[2])
        print(f"ok: {n} states, {sum(v is None for v in t.values())} undefined transitions")
    elif cmd == "run":
        print(*run(sys.argv[2], int(sys.argv[3])))
    elif cmd == "soundset":
        soundset(int(sys.argv[2]), sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 0)
    elif cmd == "soundcheck":
        soundcheck(sys.argv[2])
    else:
        print(__doc__)
