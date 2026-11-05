# analysis/ — s1-triage outputs (how to use them)

Behavioural triage of all 608 machines in `holdout.txt`. Heuristic, empirical, **no proofs/claims**.
Regenerate with the pipeline in `tools_s1/README.md`.

| file | what it is |
|---|---|
| `clusters.md` | Human-readable report: families, cluster table, **triage recommendations**, caveats, Cryptid flags, sibling groups, behavioural duplicates, then one paragraph per cluster with examples and a hypothesis. Start here. |
| `clusters.json` | Machine-readable: `machines[<machine>]` -> `id`, `cluster`, `family`, `tags`, `cryptid_flag`, `sibling_group`, `features` (growth exponent, side, sweep stats, macro-compressed snapshots, block classes, dynamics incl. transfer rule / macro fit). `meta` has duplicate and sibling groups; `clusters` has keys, sizes and flags. |
| `machines.tsv` | One line per machine: id, machine, family, cluster, growth bin, alpha, width, steps, side, structure, dynamics label, transfer ratio, coarse/windowed label, sibling group, dominant block class, flag. Easy to grep/sort. |
| `dynamics.md` | Every machine with a dominant sweep-level transfer rule (Collatz-like / multiplicative / divisive / conservative): rule, shape, fitted macro map, side-counter drift, reading. |
| `macro_fits.jsonl` | Raw per-machine macro-step map fits (`tools_s1/macro_fit.py`). |
| `collatz_robustness.json` | Transfer ratio for every F1 machine measured with tracing started at 2^22 and at 2^26. |
| `near_halt.jsonl` | For the 103 machines that enter their halting state <= 1000 times in 2^28 steps: every visit (time, local tape context) up to 2^29 steps. |
| `rare_contexts_2e36.jsonl` | For the 42 single-context rare near-halt machines: every entry into the state holding the halting transition up to 2^36 steps by direct simulation, with its 13-cell context (6 cells either side + state entered), distinct contexts per radius 1..6 (`n_contexts_by_radius`, `single_radius`) and first-seen times. |
| `sibling_consistency.json` | Label-noise check: for every same-table group, late-window (2^34..2^36) per-transition use fractions mapped to the reference table's state names, pairwise L1 distances, matched pairs (L1 < 0.01) and whether their families / dynamics labels agree; summary incl. confident contradictions. Per machine also in `clusters.json` -> `label_checks`. |
| `core_groups.json` | Groups of machines that agree on all frequently used transitions (differ only in rarely used ones). |
| `long_runs.json` | Every machine run to 2^34 and 2^36 with the validated macro simulator (`tools_s1/macrosim.c`): status (none halted), steps, width, `alpha_long` over [2^28, 2^36], `alpha_late` over [2^34, 2^36]. |
| `transition_stats.jsonl` | Exact per-transition use counts at 2^30, 2^32, 2^34, 2^36 and the time of each transition's last use; entries into the halting state (count per snapshot, last entry, growth exponent); transitions unused after 2^30 (`late_unused`); the `late_core` table. |
| `late_core_groups.json` | Machines that run the same table (up to renaming/mirror) after 2^30. |
| `snapshots.jsonl` | Run-length / block-compressed tapes at 2^30, 2^32, 2^34, 2^36 (`tape`, head shown as `A>` / `<A`; tapes with > 400 runs per side keep only the 400 runs nearest the head), token counts, shape stability, exponent growth (`tools_s1/snap_features.py`). |
| `phase_level.jsonl` | All 608 machines (F2 first, then F5-F8, then F1/F3/F4 at 13:17): phase-level configurations from a 2^32 shape-change trace (`tools_s1/trace.c`, `TRACE_SHAPECHANGE=1`; one event per run of a sweep rule), main shape key, stage totals, plateau ratios and `stage_label` (`clean-xK` / `additive(+c)` = consistent with a real exponential counter; `plateaus:irregular` = growth between stages varies — the F2 label is unverified; `few-stages(n)` = too few stages in 2^32 steps to tell). Used for the F2 sub-clusters `phase-clean` / `phase-irregular`. |
| `phase_macro.jsonl` | Supplementary: the same phase summary from macro-sim phase events to 2^36 (`tools_s1/macro_phase_batch.sh`) for the 382 machines whose direct-trace verdict was `phase-unknown`. Totals are quantised to the macro block size, so these verdicts are NOT used for families/sub-clusters; the only use is the non-integer stage ratios, each re-checked at the natural block size (`stage_maps/`). |
| `stage_maps/<id>_k<k>.tsv` | Per-stage values of the big counter (`tools_s1/stage_map.py` on `MACROSIM_K=<k>` phase events): step, x, x mod q, next stage, offset from (p/q) x, remaining tape. 175628: x' = (3x+c)/2 with parity-dependent c over 21 stages to 2^48. |
| `stage_scan.jsonl` | All 608: shape-key-free stage scan (`tools_s1/stage_scan.py` on compact macro-sim phase events, `tools_s1/macro_stage_batch.sh`, to 2^36, block size auto, event cap 50000): main block (the largest run), stage values = plateau starts of its count, last ratios and a label (`collatz-ratio-p/q`, `clean-xK`, `additive`, `bounded`, `irregular`, `smooth`, `few-stages`). Supplementary; a non-integer ratio outside F1 is re-run at longer range before it is merged into `phase_level.jsonl`. Per machine also in `clusters.json` -> `label_checks.stage_scan`. |
| `stage_maps/<id>_k12_scan.json` | stage_scan output of every long re-run (2^40-2^46, k=12) that was merged into `phase_level.jsonl` (T083 132224 / 34042, 147335 / 55861, and the x5/4 group of F7: 42170, 50436, 66704, 67137, 123029, 123915, 127983, 139727, 155900, 160345, 164391, 181655). Exact hand-extracted stage maps: `175628_k2.tsv`, `89641_k2.tsv`. |
| `same_table_groups.json` | **Exact** groups of holdouts with identical full transition tables (incl. halting transitions) up to state renaming and L/R mirror — members differ only in the start state (`start_state_in_reference`). 335 machines, 130 groups: the 608 holdouts are 403 distinct tables. No simulation involved. |
| `kmeans_check.md` | Unsupervised cross-check of the families. |
| `deep_dives.md` | Machine-specific long runs (e.g. 155226 countdown + refill), and validation on known Cryptids. |
| `cluster_hypotheses.json` | Hand-written hypothesis texts used by the report (keyed by `growth|side|structure`). |

## Families (coarse) — what to do with them

- **F1 cryptid-like** (known Cryptids 9785 Antihydra, 24009, 166535 + machines with a non-integer
  transfer ratio at sweep or macro level): skip unless you have a new idea.
- **F2 exponential counters** (integer transfer ratio >= 2, or 1/q): good targets for accelerated
  rule-based proofs (e.g. sligocki's `rust/src/validator.rs` rule sets as certificates). **Caveat:** the
  integer ratio is measured at sweep level; check the `phase-clean` / `phase-irregular` sub-cluster first —
  `phase-irregular` machines (e.g. 25239, 279) grow by varying factors between stages and may be
  Collatz-like at the phase level.
- **F3 log counters**: `doubling-records` sub-clusters are clean exponential counters (good targets);
  `irregular-record-timing` ones are messier.
- **F4 drifting engines**: translated engine + trail; translated-cycler / shift-overflow style ideas.
- **F5 cubic multi-counters**: unary blocks moved cell-by-cell; check the dynamics label per machine.
- **F6 bouncer-like**: 1:1 or additive sweep rules; bouncer deciders with longer blocks / more segments.
- **F7 lists of counters**: largest, least understood. Sub-clusters by windowed ratio: `w-8/3~`, `w-4/3~`
  (possibly Cryptid-like), `w-x2`/`c-x4` (exponential counters). Big sibling groups S01–S03.
- **F8 irregular sweepers**: no repeated-block description; substitution/fractal-like or small-counter lists.

## Quick lookups
- Machines with the same table as a given one: `clusters.json` -> `machines[m].same_table_group`.
- All Collatz-like: `grep -P "\tF1-" analysis/machines.tsv`
- Siblings of a machine: `clusters.json` -> `machines[m].sibling_group`, members in `meta.sibling_groups`.
- A machine's tape snapshots: `clusters.json` -> `machines[m].features.snapshots` (2^28 detailed sim) and
  `machines[m].features.long_snapshots` (2^30..2^36 macro sim); or `grep '"id": "25239"' analysis/snapshots.jsonl`.
- Halting-state entries up to 2^36: `grep '"id": "9129"' analysis/transition_stats.jsonl`.
- How reliable is a machine's label? `clusters.json` -> `machines[m].label_checks`: `multi_rule_sweep_ratios`
  (several frequent sweep steps with different ratios: the dyn label covers only the most frequent one),
  `matched_same_table_siblings` (siblings in the same late regime with their families) and
  `sibling_majority_family` (an alternative label). Tags `multi-rule-sweeps`, `family-differs-from-matched-sibling`,
  and the phase-level class tag (`phase-collatz` / `phase-clean` / `phase-irregular` / `phase-unknown`).
  Summary: clusters.md "Label reliability checks".
- Every entry into the halting state up to 2^36 for the 42 rare near-halt machines, with its 13-cell
  context: `grep '"id": "19849"' analysis/rare_contexts_2e36.jsonl`.
