# tools_s6 — s6-new-method / s7-invariant-learning tooling

All Python 3, no third-party packages (numpy not needed). `gcc -O2 -o tools_s6/fastsim tools_s6/fastsim.c`.

## Independent checkers (trust anchors; no imports of prover code)
| file | certificate | what it proves |
|---|---|---|
| `check_dfa.py CERTS.jsonl` | `{"machine","nstates","start","accept","delta"}` DFA over {0,1} ∪ heads | regular language of words `u h v` containing `A0`, closed under the in-place step, with no halting head ⇒ never halts |
| `check_asc.py CERTS.jsonl` | `{"machine","k","mod","cert":[{"shape","inv","res"}]}` | finite set of macro-run shapes with linear constraints + residues mod `mod` on run counts, containing the blank tape, closed under one symbolic macro step (chain step / count=1 vs >=2 split), no feasible halting step ⇒ never halts |

## Provers / learners
- `tng.py MACHINE K n` — S7 learner: token n-grams over run-length tokens, DFA, CEGAR (batched). `run_tng.py LIST OUT NPROC SIMSTEPS` (negative SIMSTEPS = blind soundness mode). `TNG(..., M)` = mod-M classes.
- `asc.py MACHINE k1,k2` — ASC prover (shape closure + mined linear invariants + Houdini). `run_asc.py LIST OUT NPROC KS SECONDS [BLIND_MACRO]`; LIST lines may carry a per-machine `k1,k2` third column. Every NONHALT is re-verified by `check_asc.py` before being counted.
- `witness.py MACHINE k` — diagnostic: data-consistent halting configuration near observed ones.
- `deep_sim.py MACHINE k|0 MAXMACRO` — accelerated simulation (chain steps), exact base-step counts; `0` = auto block size.

## Soundness test sets (`tests_s6/`)
- `sound_weak.txt` — 300 random 6-state machines halting within 50 steps (PROBLEM.md weak set; median halt step 3).
- `sound_mutants.txt` / `sound_mutants150.txt` — single-transition mutants of holdouts that halt after 300–89,596 steps (stronger: they look like holdouts).
- `soundset.py check CLAIMS` — re-simulates every claim; NONHALT on a halting machine = VIOLATION.
- `adversarial_checker_test.py CERTS` — re-checks each passing DFA against all halting single-transition mutants of its machine.

## Positive controls
`random_nonhalt200.txt` (random non-halting 6-state), `bb5_bouncers100.txt` (BB(5) bouncers from
bbchallenge-deciders), `bb5_repwl60.txt` (BB(5) RepWL machines from Coq-BB5 parameters list).
