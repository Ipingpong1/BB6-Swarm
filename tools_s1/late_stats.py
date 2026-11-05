#!/usr/bin/env python3
"""s1-triage: transition-use statistics from the long macrosim run (MACROSIM_STATS=1 + snapshots).

Inputs: macrosim auto outputs (lines with use=/last=) and snapshot JSON lines (with "use"/"last" at
2^30, 2^32, 2^34, 2^36). Counts are exact (validated against direct simulation, see notes).
Per machine (-> analysis/transition_stats.jsonl):
  halting_visits      visits to each state holding a halting transition (= uses of that state's defined
                      transition), at every snapshot; last_visit = 1-based index of the last such step
  visit_exponent      log(v_last / v_first) / log(t_last / t_first) over the snapshots (1 = the halting
                      state is part of the main loop; 0 = no visits in the window)
  late_unused         transitions used at some point but not in (first snapshot, last snapshot] (transient-only)
  late_core           the table with halting, never-used and transient-only transitions replaced by '---'
  late_core_canon     late_core canonicalised over all state permutations and L/R mirror (lexicographic min)
  halting_entry_block_contexts  macro transitions (entry state, side, k-cell block) during which the halting state
                      is entered: count, how many were applied after the first snapshot, how many first appeared after
                      it, and the top 8 by entries. Block alignment varies, so one cell-level context can appear as
                      several block contexts (an upper bound on distinct contexts at block granularity).
Groups of identical late_core_canon (>= 2 machines) -> analysis/late_core_groups.json.
Usage: python3 late_stats.py <out dir with out*.txt and snap*.jsonl> analysis/
"""
import json, sys, os, glob, re, math, itertools, collections

def parse(m):
    T = {}
    for s, g in enumerate(m.split("_")):
        for r in range(2):
            x = g[3 * r:3 * r + 3]
            T[(s, r)] = None if x[0] == "-" or x[2] not in "ABCDEF" else (x[0], x[1], "ABCDEF".index(x[2]))
    return T

def fmt(T):
    return "_".join("".join("---" if T[(s, r)] is None else "%s%s%s" % (T[(s, r)][0], T[(s, r)][1], "ABCDEF"[T[(s, r)][2]])
                            for r in range(2)) for s in range(6))

def canon_all(m):
    T = parse(m)
    best = None
    for mirror in (False, True):
        Tm = {k: (None if v is None else (v[0], ("L" if v[1] == "R" else "R") if mirror else v[1], v[2])) for k, v in T.items()}
        for perm in itertools.permutations(range(6)):
            T2 = {(perm[s], r): (None if v is None else (v[0], v[1], perm[v[2]])) for (s, r), v in Tm.items()}
            f = fmt(T2)
            if best is None or f < best:
                best = f
    return best

def main():
    d, adir = sys.argv[1], sys.argv[2]
    final = {}
    for fn in sorted(glob.glob(os.path.join(d, "out*.txt"))):
        for line in open(fn):
            mm = re.match(r"(\S+) (\S+) k=(\d+) status=(\d) steps=(\d+) .* use=(\S+) last=(\S+)", line)
            if mm:
                final[mm.group(2)] = {"id": mm.group(1), "t": int(mm.group(5)), "status": int(mm.group(4)),
                                      "use": [int(x) for x in mm.group(6).split(",")], "last": [int(x) for x in mm.group(7).split(",")]}
    snaps = collections.defaultdict(list)
    for fn in sorted(glob.glob(os.path.join(d, "snap*.jsonl"))):
        for line in open(fn):
            try:
                s = json.loads(line)
            except json.JSONDecodeError:
                continue
            snaps[s["machine"]].append({"t": s["t"], "use": s["use"], "last": s["last"], "hctx": s.get("hctx")})
    rows = []
    for m, F in final.items():
        S = sorted(snaps.get(m, []), key=lambda x: x["t"])
        if not S or S[-1]["t"] < F["t"]:
            S.append({"t": F["t"], "use": F["use"], "last": F["last"]})
        T = parse(m)
        halts = [(s, r) for (s, r), v in T.items() if v is None]
        hv = []
        for (s, r) in halts:
            o = (s, 1 - r)
            if T[o] is None:
                continue
            i = s * 2 + o[1]
            v = [x["use"][i] for x in S]
            e = None
            if len(S) >= 2 and S[0]["use"][i] > 0 and S[-1]["t"] > S[0]["t"]:
                e = round(math.log(max(v[-1], 1) / v[0]) / math.log(S[-1]["t"] / S[0]["t"]), 3)
            hv.append({"state": "ABCDEF"[s], "halting_symbol": r, "visits": v, "last_visit": S[-1]["last"][i],
                       "visits_in_window": v[-1] - v[0], "visit_exponent": e})
        hc = S[-1].get("hctx") if S[-1].get("hctx") is not None else (S[-2].get("hctx") if len(S) >= 2 else None)
        ctx = None
        if hc is not None:
            t0 = S[0]["t"]
            # [entry state, entry side (1 = from the left), k-cell block, halting-state entries per application, applications, first, last]
            ctx = {"n_block_contexts": len(hc), "active_after_first_snapshot": sum(1 for x in hc if x[6] > t0),
                   "new_after_first_snapshot": sum(1 for x in hc if x[5] > t0),
                   "top": sorted(hc, key=lambda x: -x[3] * x[4])[:8]}
        first = S[0]
        unused = [i for i in range(12) if S[-1]["use"][i] > 0 and S[-1]["use"][i] == first["use"][i]] if len(S) >= 2 else []
        Tc = dict(T)
        for i in range(12):
            if S[-1]["use"][i] == 0 or i in unused:
                Tc[(i // 2, i % 2)] = None
        core = fmt(Tc)
        rows.append({"id": F["id"], "machine": m, "t": F["t"], "snapshot_t": [x["t"] for x in S],
                     "use": [x["use"] for x in S], "last": F["last"], "halting_visits": hv, "halting_entry_block_contexts": ctx,
                     "late_unused": ["ABCDEF"[i // 2] + str(i % 2) for i in unused],
                     "never_used": ["ABCDEF"[i // 2] + str(i % 2) for i in range(12) if S[-1]["use"][i] == 0 and T[(i // 2, i % 2)] is not None],
                     "late_core": core, "late_core_states": len({i // 2 for i in range(12) if Tc[(i // 2, i % 2)] is not None}),
                     "late_core_canon": canon_all(core)})
    rows.sort(key=lambda r: int(r["id"]) if r["id"].isdigit() else 0)
    with open(os.path.join(adir, "transition_stats.jsonl"), "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    g = collections.defaultdict(list)
    for r in rows:
        g[r["late_core_canon"]].append(r["id"])
    groups = sorted([{"late_core_canon": k, "states": rows[[x["late_core_canon"] for x in rows].index(k)]["late_core_states"], "members": v}
                     for k, v in g.items() if len(v) >= 2], key=lambda x: -len(x["members"]))
    json.dump({"rule": "machines whose tables agree (up to state renaming and L/R mirror) on every transition used in "
                       "(2^30, 2^36]; transient-only, never-used and halting transitions masked",
               "window": [rows[0]["snapshot_t"][0] if rows else None, rows[0]["t"] if rows else None],
               "groups": groups}, open(os.path.join(adir, "late_core_groups.json"), "w"), indent=1)
    print("machines", len(rows), "groups", len(groups), "grouped machines", sum(len(x["members"]) for x in groups))

if __name__ == "__main__":
    main()
