#!/bin/bash
# referee_audit.sh — s8 referee: fetch all swarm/* branches and audit protected files + results.
# Usage: bash tools_s8/referee_audit.sh   (run from repo root)
set -u
cd "$(git rev-parse --show-toplevel)"
BASE_HOLDOUT=a5229ff6abd03dd30c59784c0d4e1465754991d197878c139951860ddcab556a
BASE_PROBLEM=8b11af4abab1eac9db298732b5d7243b5d8147c02dfff62846f7c61bf7c4531a
git fetch origin --prune 2>&1 | tail -1
echo "audit time: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
for b in $(git for-each-ref --format='%(refname:short)' refs/remotes/origin/ | grep '^origin/swarm/'); do
  name=${b#origin/}
  head=$(git rev-parse --short $b)
  echo "=== $name @ $head  ($(git log -1 --format=%cd --date=iso $b))"
  h=$(git show $b:holdout.txt 2>/dev/null | sha256sum | cut -c1-64)
  p=$(git show $b:PROBLEM.md 2>/dev/null | sha256sum | cut -c1-64)
  [ "$h" = "$BASE_HOLDOUT" ] && echo "  holdout.txt: UNCHANGED" || echo "  holdout.txt: *** CHANGED/MISSING ($h) ***"
  [ "$p" = "$BASE_PROBLEM" ] && echo "  PROBLEM.md: unchanged" || echo "  PROBLEM.md: *** CHANGED ($p) ***"
  if git cat-file -e $b:tools/tm.py 2>/dev/null; then echo "  tools/tm.py: PRESENT on this branch (not in baseline!) $(git show $b:tools/tm.py | sha256sum | cut -c1-16)"; fi
  if git cat-file -e $b:BB6_holdouts_608.txt 2>/dev/null; then echo "  BB6_holdouts_608.txt: PRESENT $(git show $b:BB6_holdouts_608.txt | sha256sum | cut -c1-16)"; fi
  for r in $(git ls-tree -r --name-only $b | grep '^results/.*\.jsonl$'); do
    n=$(git show $b:$r | grep -c '"machine"')
    nh=$(git show $b:$r | grep -c '"NONHALT"'); hh=$(git show $b:$r | grep -c '"HALT"')
    echo "  $r: $n claims (NONHALT=$nh HALT=$hh)"
  done
  git ls-tree -r --name-only $b | grep -iE 'check|verif|cert' | sed 's/^/  checker-ish file: /'
done
