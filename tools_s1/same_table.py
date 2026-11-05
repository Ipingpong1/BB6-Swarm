#!/usr/bin/env python3
"""s1-triage: exact same-table groups among the holdouts.

Two machines are in the same group if their full transition tables (including the halting transitions)
are identical up to a renaming of the states and an L/R mirror. Since the holdout list has no duplicates,
members then differ only in the START state: member m = reference table started in state `start`.
This is an exact table comparison (no simulation, no heuristics). A start-independent invariant / closed
tape language for the table that contains every member's initial configuration would settle all members.
Usage: python3 same_table.py holdout.txt > analysis/same_table_groups.json
"""
import sys, json, itertools, collections, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from late_stats import parse, fmt, canon_all  # noqa: E402

def mapping_to(m, ref):
    A = parse(m)
    for mirror in (False, True):
        Tm = {k: (None if v is None else (v[0], ("L" if v[1] == "R" else "R") if mirror else v[1], v[2])) for k, v in A.items()}
        for perm in itertools.permutations(range(6)):
            T2 = {(perm[s], r): (None if v is None else (v[0], v[1], perm[v[2]])) for (s, r), v in Tm.items()}
            if fmt(T2) == ref:
                return mirror, perm
    return None

def main():
    H = [l.split() for l in open(sys.argv[1]) if l.strip()]
    g = collections.defaultdict(list)
    for i, m in H:
        g[canon_all(m)].append((i, m))
    groups = []
    for ref, mem in g.items():
        if len(mem) < 2:
            continue
        rows = []
        for i, m in mem:
            mirror, perm = mapping_to(m, ref)
            rows.append({"id": i, "machine": m, "start_state_in_reference": "ABCDEF"[perm[0]], "mirrored": mirror})
        groups.append({"reference_table": ref, "members": rows})
    groups.sort(key=lambda x: (-len(x["members"]), int(x["members"][0]["id"])))
    json.dump({"rule": "identical transition tables up to state renaming and L/R mirror; members differ only in the start state",
               "n_groups": len(groups), "n_machines": sum(len(x["members"]) for x in groups),
               "n_distinct_tables": len(H) - sum(len(x["members"]) for x in groups) + len(groups), "groups": groups},
              sys.stdout, indent=1)

if __name__ == "__main__":
    main()
