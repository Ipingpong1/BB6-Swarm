#!/usr/bin/env python3
"""s1-triage: local contexts of every entry into the halting state, from direct anchor traces
(tools_s1/trace.c with anchor = the defined transition of the state holding the halting transition,
start 0, run to 2^36). Context = 6 cells left of the head, [head cell], 6 cells right, + state entered.
Output per machine: entries (t, context), number of distinct contexts, single_context flag, steps simulated,
n_contexts_by_radius[r-1] = distinct contexts when only r cells either side are kept (r = 1..6),
single_radius = largest r with a single context (0 if even the head cell + state vary), and
first_seen {context: first entry time} so a context that first appears late is visible.
Usage: python3 rare_contexts.py trace*.jsonl > analysis/rare_contexts_2e36.jsonl
"""
import json, sys

def expand(tok):
    return "".join(b * int(c) for b, _, c in (it.partition("^") for it in tok.split()))

def main():
    rows = []
    for fn in sys.argv[1:]:
        for line in open(fn):
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            ent = []
            for t, side, st, head, tok in d["events"]:
                tape = "000000" + expand(tok) + "000000"
                h = head + 6
                ent.append([t, "%s[%s]%s %s" % (tape[h - 6:h], tape[h], tape[h + 1:h + 7], "ABCDEF"[st])])
            ctx = sorted({c for t, c in ent})
            first = {}
            for t, c in ent:
                first.setdefault(c, t)
            byr = []
            for r in range(1, 7):
                byr.append(len({c[6 - r:6] + c[6:9] + c[9:9 + r] + c[15:] for t, c in ent}))
            single_r = max([r for r in range(1, 7) if byr[r - 1] == 1] or [0])
            rows.append({"id": d["id"], "machine": d["machine"], "anchor_transition": d["anchor"], "steps": d["steps"],
                         "n_entries": len(ent), "n_contexts": len(ctx), "single_context": len(ctx) == 1,
                         "n_contexts_by_radius": byr, "single_radius": single_r,
                         "contexts": ctx, "first_seen": first, "entries": ent})
    rows.sort(key=lambda r: int(r["id"]))
    for r in rows:
        print(json.dumps(r))

if __name__ == "__main__":
    main()
