#!/usr/bin/env python3
"""s1-triage: analyse visits to the halting state ("near-halt events").

Input: tools_s1/trace output where each machine was traced with anchor = the non-halting transition of the
state that holds the halting ('---') transition, from step 0 (so every event is a visit to that state
which did NOT halt). For each visit we recover the local tape context around the head (head cell is
the cell read by that transition) and summarise: number of visits, times, ratio of successive gaps,
and how many distinct local contexts occur.

Usage: python3 near_halt.py <trace.jsonl> <halt_visits.json> > out.jsonl
Heuristic only.
"""
import json, sys

def expand(tok):
    out = []
    for it in tok.split():
        b, _, c = it.partition("^")
        out.append(b * int(c))
    return "".join(out)

def main():
    rows = []
    for line in open(sys.argv[1]):
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        ev = d["events"]
        visits = []
        for t, side, st, head, tok in ev:
            tape = expand(tok)
            # the event is recorded after the transition fired: head moved one cell. Context = 4 cells each side
            # of the *current* head plus the state entered.
            lo = max(0, head - 4)
            ctx = tape[lo:head] + "[" + (tape[head] if head < len(tape) else "0") + "]" + tape[head + 1:head + 5]
            visits.append((t, ctx, "ABCDEF"[st], head, len(tape)))
        times = [v[0] for v in visits]
        gaps = [b - a for a, b in zip(times, times[1:])]
        ratios = [round(gaps[i + 1] / gaps[i], 3) for i in range(len(gaps) - 1) if gaps[i] > 0]
        ctxs = {}
        for v in visits:
            ctxs[v[1] + " " + v[2]] = ctxs.get(v[1] + " " + v[2], 0) + 1
        at_edge = sum(1 for v in visits if v[3] <= 1 or v[3] >= v[4] - 2)
        rows.append({
            "id": d["id"], "machine": d["machine"], "anchor": d.get("anchor"), "n_visits": len(visits),
            "sim_steps": d["steps"], "first_times": times[:12], "last_times": times[-6:],
            "gap_ratios_tail": ratios[-10:], "n_contexts": len(ctxs),
            "top_contexts": sorted(ctxs.items(), key=lambda kv: -kv[1])[:5],
            "frac_at_tape_edge": round(at_edge / max(len(visits), 1), 3),
        })
    for r in rows:
        print(json.dumps(r))

if __name__ == "__main__":
    main()
