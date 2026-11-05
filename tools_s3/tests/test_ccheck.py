import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from ccheck import check_certificate, CheckError, parse_config, Checker

def ok(cert):
    check_certificate(cert); return True
def bad(cert):
    try: check_certificate(cert)
    except CheckError as e: return True
    return False

T = []
# 1. trivial translated cycler
T.append(('cycler', ok, {"machine": "1RA---_------",
  "shapes": [{"name": "S", "config": "0^inf 1^n A> 0^inf", "proof": [["steps", 1], ["goal", "S", {"n": "n+1"}]]}],
  "start": {"proof": [["steps", 1], ["goal", "S", {"n": "1"}]]}}))
# 2. halting machine claimed nonhalting must fail
T.append(('halter', bad, {"machine": "1RB---_1LA---",
  "shapes": [{"name": "S", "config": "0^inf 1^n A> 0^inf", "proof": [["steps", 1], ["goal", "S", {"n": "n+1"}]]}],
  "start": {"proof": [["steps", 1], ["goal", "S", {"n": "1"}]]}}))
# 3. goal mismatch must fail
T.append(('mismatch', bad, {"machine": "1RA---_------",
  "shapes": [{"name": "S", "config": "0^inf 1^n A> 0^inf", "proof": [["steps", 1], ["goal", "S", {"n": "n+2"}]]}],
  "start": {"proof": [["steps", 1], ["goal", "S", {"n": "1"}]]}}))
# 4. zero-step loop must fail
T.append(('nostep', bad, {"machine": "1RA---_------",
  "shapes": [{"name": "S", "config": "0^inf 1^n A> 0^inf", "proof": [["goal", "S", {"n": "n"}]]}],
  "start": {"proof": [["steps", 1], ["goal", "S", {"n": "1"}]]}}))
# 5. bouncer-ish: A sweeps right over 1s, writes 1, B sweeps left, repeat.  A0->1LB A1->1RA B0->1RA B1->1LB
#    0^inf 1^n A> 0^inf -> (A0) 0^inf 1^n <B 1 -> chain left -> 0^inf <B 1^n+1 -> B0: 1RA -> 0^inf 1 A> 1^n+1 -> chain
T.append(('bouncer', ok, {"machine": "1LB1RA_1RA1LB",
  "shapes": [{"name": "S", "config": "0^inf 1^n A> 0^inf", "proof": [["steps", 1], ["chain"], ["steps", 1], ["chain"], ["steps", 1], ["goal", "S", {"n": "n+2"}]]}],
  "start": {"proof": [["steps", 3], ["goal", "S", {"n": "2"}]]}}))
# 5b. same with run_to
T.append(('bouncer-run', ok, {"machine": "1LB1RA_1RA1LB",
  "shapes": [{"name": "S", "config": "0^inf 1^n A> 0^inf", "proof": [["run_to", "0^inf 1^n+2 A> 0^inf"], ["goal", "S", {"n": "n+2"}]]}],
  "start": {"proof": [["run_to", "0^inf 1 1 A> 0^inf"], ["goal", "S", {"n": "2"}]]}}))
# 6. sligocki counter-induction example (rule with IH used twice) -- rule part only, plus wrong IH use
counter_rules = [
  {"name": "P", "lhs": "0^n 1 0 0 B> 0", "rhs": "1^n+1 0 0 B> 0", "induction": "n",
   "base": [],
   "step": [["ih", {"n": "n"}], ["steps", 5], ["chain"], ["steps", 1], ["chain"], ["steps", 10], ["ih", {"n": "n"}]]}]
T.append(('counter-rule', ok, {"machine": "1RB1LA_0LC0RB_0LD0LB_1RE---_1LE1LA", "rules": counter_rules,
   "shapes": [{"name": "S", "config": "0^inf 1^n A> 0^inf", "proof": [["steps", 1], ["goal", "S", {"n": "n"}]]}],
   "start": {"proof": [["steps", 1], ["goal", "S", {"n": "0"}]]}}))
# (the shapes part above is bogus on purpose? no: S proof fails) -> expect bad overall
T[-1] = ('counter-rule-badshape', bad, T[-1][2])
bad_ih = json.loads(json.dumps(counter_rules)); bad_ih[0]['step'][0] = ["ih", {"n": "n+1"}]
T.append(('counter-badih', bad, {"machine": "1RB1LA_0LC0RB_0LD0LB_1RE---_1LE1LA", "rules": bad_ih,
   "shapes": [], "start": {"proof": []}}))

ge_ok = {"machine": "1RA---_------",
  "shapes": [{"name": "S", "config": "0^inf 1^a 0 1^b A> 0^inf", "proof": [["steps", 1],
     ["split", "a", "ge", "b", 1, "z", [
        [["goal", "S", {"a": "b+1+z", "b": "b+1"}]],
        [["goal", "S", {"a": "b", "b": "b+1"}]],
        [["goal", "S", {"a": "a", "b": "a+z+2"}]]]]]}],
  "start": {"proof": [["steps", 1], ["assert", "0^inf 1 A> 0^inf"], ["steps", 0], ["goal", "S", {"a": "0", "b": "0"}]]}}
T.append(('ge-split-badstart', bad, ge_ok))
ge_ok2 = json.loads(json.dumps(ge_ok)); ge_ok2["machine"] = "1RA---_------"
ge_ok2["start"] = {"proof": [["steps", 1], ["goal", "S", {"a": "0", "b": "0"}]]}
# start: 0^inf A> 0^inf -> 0^inf 1 A> 0^inf  which is not '1^0 0 1^0 A>' (= 0 A>) -> must fail; use a shape-compatible machine instead
T.append(('ge-split-wrongstart', bad, ge_ok2))
ge_bad = json.loads(json.dumps(ge_ok)); ge_bad["shapes"][0]["proof"][1][5] = "a"
T.append(('ge-split-nonfresh', bad, ge_bad))
ge_bad2 = json.loads(json.dumps(ge_ok)); ge_bad2["shapes"][0]["proof"][1][6] = ge_bad2["shapes"][0]["proof"][1][6][:2]
T.append(('ge-split-missing-branch', bad, ge_bad2))

def ge_shape_only():
    from ccheck import Checker, parse_config, check_rules
    import ccheck
    ck = Checker(ge_ok["machine"])
    c = parse_config(ge_ok["shapes"][0]["config"]); shapes = {"S": c}
    def goal(cc, steps, ins):
        t = shapes[ins[1]].subst({k: ccheck.parse_expr(v) for k, v in ins[2].items()})
        if not ck.equal(cc, t): raise CheckError('mismatch %r %r' % (cc, t))
        return True
    ck.run_proof(c.copy(), ge_ok["shapes"][0]["proof"], goal, {})
    return True

def rule_only(machine, rules):
    ck = Checker(machine)
    cert = {"machine": machine, "rules": rules, "shapes": [], "start": {"proof": []}}
    try: check_certificate(cert)
    except CheckError as e:
        msg = str(e)
        return 'start' in msg or 'goal' in msg or 'without' in msg, msg
    return True, ''

if __name__ == '__main__':
    fails = 0
    for name, f, cert in T:
        r = f(cert); print('%-24s %s' % (name, 'PASS' if r else 'FAIL')); fails += (not r)
    r, msg = rule_only("1RB1LA_0LC0RB_0LD0LB_1RE---_1LE1LA", counter_rules)
    print('%-24s %s %s' % ('counter-rule-only', 'PASS' if r else 'FAIL', msg[:200])); fails += (not r)
    try: r = ge_shape_only()
    except CheckError as e: r = False; print(e)
    print('%-24s %s' % ('ge-split-shape-proof', 'PASS' if r else 'FAIL')); fails += (not r)
    print('failures:', fails)
