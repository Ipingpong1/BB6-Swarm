#!/usr/bin/env python3
"""s3-counters: prove a single macro rule LHS -> RHS (full configs with variables) with the autoprover and
verify it with ccheck (rules-only).  usage: prove_rule.py <machine> "<lhs>" "<rhs>" [out.json]"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.setrecursionlimit(50000)
import autoprove as A, ccheck
from ccheck import parse_config
m, lhs, rhs = sys.argv[1], sys.argv[2], sys.argv[3]
P = A.Prover(m)
L = parse_config(lhs); R = parse_config(rhs)
try:
    pr = P.simulate(L.copy(), A.EqStop(P.ck, R), 20000)
except A.Fail as e:
    print('FAIL', str(e)[:500]); sys.exit(1)
rule = {'name': 'MACRO', 'lhs': repr(L), 'rhs': repr(R), 'induction': None, 'proof': pr}
cert = {'machine': m, 'rules': P.rules + [rule], 'shapes': [], 'start': {'proof': []}}
out = ccheck.check_rules_only(cert)
print('VERIFIED:', out[-1])
if len(sys.argv) > 4: json.dump(cert, open(sys.argv[4], 'w'), indent=1)
