#!/usr/bin/env python3
"""s3-counters driver: autoprove a machine from given shapes, write certificate, verify with ccheck.
usage: prove.py <machine> <outfile.json> <shape> [<shape> ...]"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from autoprove import prove_shapes
import ccheck
m = sys.argv[1]; out = sys.argv[2]; shapes = sys.argv[3:]
cert, msg, P = prove_shapes(m, shapes, verbose='-v' in os.environ.get('AP', ''))
print('autoprove:', msg[:3000])
if cert:
    json.dump(cert, open(out, 'w'), indent=1)
    try:
        lines = ccheck.check_certificate(json.load(open(out)))
        print('ccheck: VALID (%d rules, %d shapes)' % (len(cert['rules']), len(cert['shapes'])))
    except ccheck.CheckError as e:
        print('ccheck: INVALID', str(e)[:2000]); sys.exit(2)
else: sys.exit(1)
