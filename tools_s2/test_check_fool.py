#!/usr/bin/env python3
"""test_check_fool.py -- mutation test for check_fool.py.

For every VALID ctl-fool-v1 certificate in the input, apply mutations that should make it invalid
(or keep it valid only for a genuine reason) and count how many check_fool rejects.  Accepted mutants
are printed so they can be inspected by hand.

    python3 test_check_fool.py CERTS.jsonl [MAXCERTS]
"""
import copy
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_fool


def mutants_v2(c, rng):
    n = len(c["vertices"])
    w = c["witnesses"]
    i = rng.randrange(len(w))
    m = copy.deepcopy(c); m["witnesses"][i][3] += 1; yield "steps+1", m
    if w[i][3] > 0:
        m = copy.deepcopy(c); m["witnesses"][i][3] -= 1; yield "steps-1", m
    m = copy.deepcopy(c); del m["witnesses"][i]; yield "drop_witness", m
    m = copy.deepcopy(c); m["witnesses"][i][2] ^= 1; yield "dir_flip", m
    m = copy.deepcopy(c); m["N"] += 1; yield "N+1", m
    m = copy.deepcopy(c); m["side"] = "R" if c["side"] == "L" else "L"; yield "side_flip", m
    m = copy.deepcopy(c)
    if len(m["witnesses"][i]) == 4:
        m["witnesses"][i].append(1)
    m["witnesses"][i][4] += 1; yield "rep+1", m
    if len(w[i]) > 4 and w[i][4] > 1:
        m = copy.deepcopy(c); m["witnesses"][i][4] -= 1; yield "rep-1", m
    j = rng.randrange(n)
    m = copy.deepcopy(c); m["vertices"][j][1] += 1; yield "cut+1", m
    if c["vertices"][j][1] > 0:
        m = copy.deepcopy(c); m["vertices"][j][1] -= 1; yield "cut-1", m
    m = copy.deepcopy(c); m["vertices"][j][0] += 1; yield "time+1", m
    m = copy.deepcopy(c); m["vertices"][j][0] -= 1; yield "time-1", m
    m = copy.deepcopy(c); m["vertices"].append([c["vertices"][j][0] + 7, 0]); m["N"] += 1; yield "extra_vertex", m
    rows = c["machine"].split("_")
    q, b = rng.randrange(len(rows)), rng.randrange(2)
    t = rows[q][3 * b:3 * b + 3]
    if "-" not in t:
        rows2 = list(rows)
        rows2[q] = rows[q][:3 * b] + t[0] + ("L" if t[1] == "R" else "R") + t[2] + rows[q][3 * b + 3:]
        m = copy.deepcopy(c); m["machine"] = "_".join(rows2); yield "machine_dirflip", m
    if n >= 2:
        a, b2 = rng.sample(range(n), 2)
        m = copy.deepcopy(c); m["vertices"][a], m["vertices"][b2] = c["vertices"][b2], c["vertices"][a]
        yield "swap_vertices", m


def mutants(c, rng):
    if c["format"] in ("ctl-fool-v2", "ctl-fool-v3"):
        yield from mutants_v2(c, rng)
        if c["format"] == "ctl-fool-v3":
            m = copy.deepcopy(c); m["grid"] = (c["grid"] + 1) % c["k"]
            if c["k"] > 1:
                yield "grid+1", m
            m = copy.deepcopy(c); m["k"] += 1; m["grid"] = min(c["grid"], m["k"] - 1); yield "k+1", m
            if c["k"] > 1:
                m = copy.deepcopy(c); m["k"] -= 1; m["grid"] = min(c["grid"], m["k"] - 1); yield "k-1", m
        return
    n = len(c["times"])
    w = c["witnesses"]
    i = rng.randrange(len(w))
    m = copy.deepcopy(c); m["witnesses"][i][3] += 1; yield "steps+1", m
    if w[i][3] > 0:
        m = copy.deepcopy(c); m["witnesses"][i][3] -= 1; yield "steps-1", m
    m = copy.deepcopy(c); del m["witnesses"][i]; yield "drop_witness", m
    m = copy.deepcopy(c); m["witnesses"][i][2] ^= 1; yield "dir_flip", m
    m = copy.deepcopy(c); m["N"] += 1; yield "N+1", m
    m = copy.deepcopy(c); m["side"] = "R" if c["side"] == "L" else "L"; yield "side_flip", m
    j = rng.randrange(n)
    m = copy.deepcopy(c); m["times"][j] += 1; yield "time+1", m
    m = copy.deepcopy(c); m["times"][j] -= 1; yield "time-1", m
    m = copy.deepcopy(c); m["times"].append(c["times"][j] + 7); m["N"] += 1; yield "extra_time", m
    # machine perturbation: flip one move direction
    rows = c["machine"].split("_")
    q, b = rng.randrange(len(rows)), rng.randrange(2)
    t = rows[q][3 * b:3 * b + 3]
    if "-" not in t:
        rows2 = list(rows)
        rows2[q] = rows[q][:3 * b] + t[0] + ("L" if t[1] == "R" else "R") + t[2] + rows[q][3 * b + 3:]
        m = copy.deepcopy(c); m["machine"] = "_".join(rows2); yield "machine_dirflip", m
    # swap the order of two times (indices in witnesses then refer to swapped configurations)
    if n >= 2:
        a, b2 = rng.sample(range(n), 2)
        m = copy.deepcopy(c); m["times"][a], m["times"][b2] = c["times"][b2], c["times"][a]
        yield "swap_times", m


def main():
    certs = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
    maxc = int(sys.argv[2]) if len(sys.argv) > 2 else len(certs)
    rng = random.Random(5)
    tot = rej = 0
    acc = {}
    for c in certs[:maxc]:
        ok, why = check_fool.check(c)
        if not ok:
            print("input certificate INVALID:", c["machine"], why)
            continue
        for name, m in mutants(c, rng):
            tot += 1
            try:
                ok, why = check_fool.check(m)
            except Exception as ex:
                ok, why = False, "exception %r" % ex
            if ok:
                acc.setdefault(name, []).append((c["machine"], c["side"], c["N"]))
            else:
                rej += 1
    print("mutants %d, rejected %d" % (tot, rej))
    for name, l in sorted(acc.items()):
        print("ACCEPTED %s: %d, e.g. %r" % (name, len(l), l[:3]))


if __name__ == "__main__":
    main()
