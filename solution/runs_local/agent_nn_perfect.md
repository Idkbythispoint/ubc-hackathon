# Neural policy for the perfect driver: behaviour cloning, then evolution-strategy RL

Agent report, 2026-11-29 (about 01:50 to 05:10 local). Every number below was measured in this session. The command that produced it is given with it. All commands run from `solution/` with `../.venv/Scripts/python.exe -W ignore`, unless marked as run from the project root.

## Bottom line

| policy | official test.py, public weighted (ds1 / ds2 / ds3 / ds4 / ds5) | 300 held-out generated stints (6300000+), mean | paired vs teacher | low-charge subset (n 158), paired vs teacher | gate fails | lowest V |
|---|---|---|---|---|---|---|
| teacher `team_submission.py` (official test.py re-run this session) | 76.92 (73.65 / 80.44 / 75.49 / 80.43 / 74.40) | 74.153 | — | — | 0 | 399.5 |
| **BC** `nn_perfect_bc.py` | **76.93** (73.65 / 80.42 / 75.48 / 80.52 / 74.39) | 74.144 | −0.009 ± 0.009 | −0.002 ± 0.015 | 0 | 399.9 |
| **BC + RL (ES)** `nn_perfect.py` | **76.97** (73.73 / 80.51 / 75.52 / 80.46 / 74.46) | **74.278** | **+0.125 ± 0.014** | +0.128 ± 0.018 | 0 | 399.4 |

- **RL against BC, paired on the same 300 test stints: +0.134 ± 0.015.** RL is better on 245 stints and worse on 55. The gain splits into pace +0.055, energy +0.013, chatter −0.002 and lift-window F1 +0.067; the mean time lost is 0.020 s smaller.
- On the low-charge stints (n 158) RL beats BC by +0.130 ± 0.021. On the others (n 142) it beats BC by +0.139 ± 0.021.
- **RL helped, but only a little.** It adds about a seventh of a point per stint, it is clearly outside the noise, and it held on a test set never used for selection.
- BC alone reproduces the teacher, to within −0.009 ± 0.009 on generated stints.
- RL never ran on the public files, and the BC public scores are in-sample (BC trained on them).
- But the generated stints are rebuilt from laps of the public files, so the small public gain (76.93 → 76.97) is not independent evidence. The evidence is the 300 held-out generated stints.
- Average time per step under test.py: 0.059–0.069 ms for `nn_perfect.py` and 0.067–0.072 ms for `nn_perfect_bc.py`, against 0.038–0.044 ms for the teacher. The target is under 1 ms.

## What is learned and what is still hand-built (honest framing)

- **The network decides:** the per-row lift cue. That replaces the teacher's final per-row comparisons:
  - row mode: value > 0;
  - learned pulses: the start/stop latch inside the planned window, one pulse per stretch;
  - the first-lap legacy pulse rule;
  - the "hold" rule (keep the light on through rows where it changes nothing).
- **The network does not decide; this still runs as hand-written code:**
  - all of the teacher's state estimation and planning: power calibration, the shadow no-cue run, saved-energy and time-lost bookkeeping, lap memory, the shadow-pulse planner, the per-lap price controllers, the row-mode switch, and the old first-lap price brain;
  - the network reads their outputs as features.
- **In row mode the label is close to the sign of one input** (`val_row`), so imitation there is easy. The pulse latch is the hard part: 99.71 % accuracy.
- **Hard rules on top of the network:**
  - the voltage shield: derate cue, its hold and its bridge;
  - the limp-home SoC reserve;
  - the first-row bookkeeping cue.
- **The SoC guard is not a separate hard rule.** In the teacher it acts by lowering the price at lap start, and the network sees that price as a feature. Its result was checked instead: no SoC-gate failure on any stint. The lowest final SoC on low-charge test stints is 18.98 % (RL) and 18.90 % (BC), against 18.89 % for the teacher.
- **The teacher's own decision is not a network input.**

## Design

1. **Instrumented teacher** (`nn_core.py`):
   - It is a copy of `team_submission.py`. `cand_v10.py` is the same at its defaults; I copied the shipped file so parity with the official scores is exact.
   - Only `Policy.step` changes. Right before the voltage shield it builds a 42-value feature vector, records the teacher's label, and, if a network is loaded, replaces the cue with the network's output.
   - All bookkeeping afterwards uses the cue that was actually played.
   - With `NET = None` it reproduces the teacher exactly: 73.651 / 80.441 / 75.491 / 80.431 / 74.397, the same as `team_submission.py` in fastsim.
   - Recorded labels equal the final teacher cue on 100 % of unforced rows. This was checked on the public stints and on all 5,494,008 generated rows.
   - On the 10,660 forced rows the final cue was always 1.
   - The forward pass is numpy only: `x' = clip((x − μ)/σ, ±6)`, then `tanh(W1 x' + b1)`, then `tanh(W2 · + b2)`, then `w3 · + b3`; cue if the result is > 0.
2. **Network:** 42 → 64 → 64 → 1, tanh, 6,977 weights. BC was trained with PyTorch 2.11 + CUDA 12.8 on the RTX 4070, used for training only. Weights are exported to JSON and then embedded in the strategy files by `nn_export.py`. Deployment needs only numpy.
3. **BC data:**
   - The teacher drove 2,000 generated stints (seeds 6000000–6001999, mix), keeping 20 % of rows at random: 5,494,008 rows. All 68,750 rows of the five public stints were added.
   - 10,660 forced rows (shield or limp) were excluded from the loss.
   - Stints 6001900+ were held out for accuracy: 274,568 rows.
   - Commands: `nn_collect.py 2000 6000000 0.2 runs_local/nn_perfect/bc_gen.npz 6` and `nn_collect.py 0 -1 1.0 runs_local/nn_perfect/bc_public.npz 5`.
4. **DAgger** was planned but not needed: the closed-loop BC gap was already −0.006 ± 0.011.
5. **RL by an evolution strategy** (`nn_es.py`):
   - Antithetic Gaussian perturbations of all 6,977 weights.
   - P = 8 direction pairs per generation and M = 12 fresh generated stints per generation (seeds 7000000 + 12g + j). The same stints are used for all 16 candidates, so the random numbers are common.
   - Fitness is the mean stint score from the real scorer (fastsim, identical arithmetic). Fitnesses are rank-shaped.
   - The step is Adam (lr 0.002, σ 0.02) plus an L2 pull toward the BC weights, coefficient 1.0 on the gradient (the BC regulariser).
   - Every 5 generations the centre is validated on 150 fixed stints (6200000–6200149), paired against the teacher and against BC on the same seeds.
   - A checkpoint counts as the new best only if it beats the previous best, has no gate failures, and beats BC by more than 1.5 SE.
   - Training never used the public files.
   - Run: `nn_es.py runs_local/nn_perfect/bc_net.json runs_local/nn_perfect/es_run1 --gens 400 --pairs 8 --stints 12 --sigma 0.02 --lr 0.002 --l2 1.0 --val_n 150 --val_every 5 --workers 6 --hours 2.5 --patience 8 --layers all`
   - It stopped at the 2.5 h limit after 198 generations (mean 39 s each). Best checkpoint: generation 195.
   - All 198 generations logged "fails 0", that is 0 gate failures in 38,016 training rollouts (`grep "^gen" es_log.txt | grep -vc "fails 0 "` gives 0).
6. **Why these ES settings:** a signal probe (`nn_es_probe.py`, log `runs_local/nn_perfect/probe.log`) checked whether the per-direction score difference measured on two disjoint stint batches agrees between the batches:
   - all layers, σ 0.02, 10 directions × 12 stints: corr(A, B) +0.45;
   - all layers, σ 0.02, 6 directions × 6 stints: +0.33;
   - all layers, σ 0.05: −0.31 (too large; per-stint |Δ| 0.74);
   - output layer only, σ 0.1: +0.34, but tiny effects (|Δ| 0.03);
   - last two layers, σ 0.04: −0.27.
   - Only all layers at σ 0.02 showed a usable signal, so that is what ran.

## Observation (42 features, `nn_core.FEATURES`)

- **Row value terms:**
  - `save` (% SoC a lift on this row saves), `loss` (seconds lost), `f1v` (lift-window term);
  - `val_row` (row-mode value at the row price), `val_t1` (pulse value at the pulse price).
- **Prices and budget state:**
  - log row price, log pulse price, log lift-window weight;
  - seconds lost so far (scorer scale), % saved so far, laps left;
  - projected no-cue finish;
  - flags: lap history exists, row mode, pulse mode, energy counts, gate-driven price.
- **Track and car:**
  - estimated distance to the driver's next brake, track distance to the next brake zone;
  - throttle, braking flag;
  - speed minus estimated logged speed, speed, voltage margin above 392 V;
  - sin and cos of lap distance.
- **Cue history:** previous cue, log run length of the current cue state, switches in the current approach.
- **Context flags and values:**
  - acts (throttle > 5 % and not braking), in lift window, in approach (≤ 90 m), in braking zone, off throttle;
  - planned pulse exists, plus its start and end relative to the car (±60 m);
  - legacy pulse eligibility and `t_brake − t*`;
  - SoC, margin to the limp reserve, row-energy flag.

## BC results

Training curve (`nn_bc_train.py runs_local/nn_perfect/bc_net.json runs_local/nn_perfect/bc_gen.npz runs_local/nn_perfect/bc_public.npz --epochs 15`, 35 s on the GPU, Adam with one-cycle lr 2e-3, batch 8192):

| epoch | 1 | 2 | 3 | 5 | 8 | 10 | 12 | 15 |
|---|---|---|---|---|---|---|---|---|
| train loss | 0.3717 | 0.0781 | 0.0265 | 0.0113 | 0.0074 | 0.0061 | 0.0052 | 0.0046 |
| val accuracy | 0.9322 | 0.9868 | 0.9929 | 0.9962 | 0.9972 | 0.9978 | 0.9983 | **0.99854** |

Validation accuracy by group (held-out stints 6001900–6001999):

| group | rows | accuracy | false cues | missed cues |
|---|---|---|---|---|
| row mode | 211,248 | 0.99884 | 113 | 131 |
| pulse mode | 53,726 | 0.99711 | 89 | 66 |
| other (first lap, legacy pulses) | 9,594 | 0.99990 | 1 | 0 |
| rows where the label differs from the previous cue | 34,316 | 0.99312 | 131 | 105 |

Closed loop (the network drives), BC:
- **200 held-out stints 6100000+:** 73.705 against the teacher's 73.711, paired −0.006 ± 0.011. Low-charge subset (n 120): +0.011 ± 0.015. 0 fails, lowest voltage 400.1 V. Command: `nn_eval.py runs_local/nn_perfect/bc_net.json 200 6100000 runs_local/nn_perfect/eval_bc_6100000.json 6`.
- **300 test stints 6300000+:** see the table at the top.

## RL training curve (validation, 150 fixed stints 6200000+, paired)

| gen | val mean | vs BC | vs teacher | fails | lowest V |
|---|---|---|---|---|---|
| 0 (BC) | 74.084 | — | −0.028 ± 0.012 | 0 | 400.1 |
| 10 | 74.112 | +0.028 ± 0.014 | +0.000 ± 0.016 | 0 | 400.0 |
| 20 | 74.136 | +0.052 ± 0.016 | +0.024 ± 0.017 | 0 | 400.1 |
| 30 | 74.157 | +0.073 ± 0.018 | +0.045 ± 0.017 | 0 | 400.0 |
| 40 | 74.180 | +0.096 ± 0.018 | +0.068 ± 0.018 | 0 | 400.0 |
| 50 | 74.200 | +0.116 ± 0.020 | +0.088 ± 0.019 | 0 | 400.0 |
| 75 | 74.190 | +0.106 ± 0.018 | +0.078 ± 0.018 | 0 | 400.0 |
| 100 | 74.210 | +0.126 ± 0.023 | +0.098 ± 0.021 | 0 | 400.1 |
| 125 | 74.215 | +0.131 ± 0.023 | +0.103 ± 0.021 | 0 | 400.1 |
| 150 | 74.208 | +0.124 ± 0.024 | +0.096 ± 0.022 | 0 | 400.0 |
| 160 | 74.243 | +0.159 ± 0.026 | +0.131 ± 0.021 | 0 | 400.0 |
| 180 | 74.239 | +0.155 ± 0.025 | +0.127 ± 0.020 | 0 | 400.0 |
| **195 (kept)** | **74.246** | **+0.162 ± 0.027** | +0.134 ± 0.023 | 0 | 400.5 |

- Most of the gain came in the first 50 generations. After that progress was slow but not finished: new bests appeared at 155, 160 and 195.
- **The run was stopped by its time limit while still improving slightly.** I kept the best validated checkpoint.
- The validation gain (+0.162) is a little above the unbiased test gain (+0.134 ± 0.015). That is expected from picking the best of about 40 validations.
- Full log: `runs_local/nn_perfect/es_run1/es_log.txt`.

## Final evaluation commands

- **Generated stints:** `nn_eval.py runs_local/nn_perfect/es_best_g195.json 300 6300000 runs_local/nn_perfect/eval_es_6300000.json 6`, the same for `bc_net.json`, then `nn_compare.py runs_local/nn_perfect/eval_bc_6300000.json runs_local/nn_perfect/eval_es_6300000.json`.
- **Official scorer**, run from the project root: `.venv/Scripts/python.exe -W ignore test.py --strategy solution/nn_perfect.py --data-dir "Data for Algorithm" --public-only --plots-dir solution/runs_local/nn_perfect/plots_nn_perfect --json-out solution/runs_local/nn_perfect/official_nn_perfect.json`, and the same for `nn_perfect_bc.py`.
- Official public scores agree with fastsim to 0.01 for every stint.

## Hard-rule overrides (300 test stints, 4,122,759 rows)

- **Rows held by the voltage derate cue**, like for like: RL 6,401, BC 6,361, teacher 6,432.
- **Shield (derate plus bridge) turned a network 0 into a 1** on 6,566 rows with RL and 6,539 rows with BC (0.16 %), in 74 of the 300 stints.
- **Limp-home reserve** fired on 0 rows.
- **Public stints:** 0 shield rows and 0 limp rows.
- Lowest voltage: 399.4 V (RL), 399.9 V (BC), 399.5 V (teacher). No gate failure for any policy.
- The network cues on 29.3 % of rows (RL 1,207,879).

## What failed, was changed, or was not checked

- **Cloud box not used.** The coordinator (an agent message) offered a vast.ai box. The permission system refused uploading project code and data to it, and I did not work around that. ES ran locally with 6 workers, as the original rules allow.
- **One MemoryError** occurred, in an ES probe, inside `gen.sources()` reading a CSV; free RAM was about 5 GB because of other programs. That probe was repeated. ES itself never failed.
- **Two bugs found and fixed during the work:**
  - the output-layer scalar conversion in the numpy forward pass;
  - `nn_eval.py` sorting the public stints in reverse; the cached teacher file was re-ordered, not re-run.
- **Not checked:**
  - the hidden composite stress-test file, which is not available;
  - a human driver (this is the perfect-driver model only);
  - DAgger, longer ES runs, other network sizes, PPO;
  - whether the ES gain survives on the hidden stint.
- The ES gain is small (+0.13 per stint). It comes mostly from F1 and pace, that is from the timing of cue edges, not from saving more energy.
- Protected files were not modified: `team_submission.py` md5 is `8f2f99a65d5b2b0f4af1375e23caea8c`, unchanged. No git commands were run. Drive E: was not touched.

## Files

- `solution/nn_perfect.py`: BC + RL strategy (gen-195 weights embedded, numpy only). Runs directly under test.py.
- `solution/nn_perfect_bc.py`: BC-only strategy.
- `solution/nn_core.py`: instrumented teacher plus the network layer (the source of both exports).
- `solution/nn_lib.py`: run helpers.
- `solution/nn_collect.py`: BC / DAgger data collection.
- `solution/nn_bc_train.py`: torch BC training.
- `solution/nn_es.py`: evolution strategy.
- `solution/nn_es_probe.py`: ES signal probe.
- `solution/nn_eval.py`: closed-loop paired evaluation.
- `solution/nn_compare.py`: paired comparison of two evaluations.
- `solution/nn_export.py`: weights to standalone file.
- `solution/runs_local/nn_perfect/`:
  - networks: `bc_net.json`, `es_best_g195.json`, `es_run1/{best,last}.json`;
  - logs: `bc_train.log`, `es_run1/es_log.txt`, `probe.log`;
  - evaluations: `eval_*.json` / `.log`, `official_*.json` / `.log`, `plots_*`;
  - teacher caches: `teacher_*.json`;
  - training data: `bc_gen.npz`, `bc_public.npz`.
- PyTorch 2.11.0+cu128 was installed into the project venv (`runs_local/nn_perfect/torch_install.log`); numpy was unchanged at 2.5.5.
