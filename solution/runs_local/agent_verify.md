# agent_verify: attempt to break hind_blocks2.py, hind_blocks3.py and driver_mode.py

**Verdict.** I found no bug that makes the reported official scores wrong. All five claims hold as measurement claims. I did find three real defects in what the planners are given. None of them changes the reported 72.47 / 68.78, but they mean the planners work with the wrong costs:

- **(A) Lap seam.** `driver_mode` plans each lap on its own, and all 21 lap changes fall inside an approach. The planner therefore assumes about 2 fewer events per seam than the scorer books.
- **(B) Policy calibration.** cand_v10 calibrates `k_pow` on the cue it chose itself, not the cue that was played. As a result the row "save" values in `driver_mode` and in `record(forced=...)` are about 8 % too low.
- **(C) Time cost of a block.** The per-row time loss does not add up over a block. For blocks of 5, 15 and 30 rows, the summed row values give only 53–90 % of the true time cost (60–64 % at 5 rows, 53–69 % at 15).

There is also a minor file defect: `driver_mode.py` line 103 appends JSON, and `driver_mode_ds1_ds5.json` no longer parses.

No audited file was changed.

My files:
- Scripts: `solution/verify_common.py`, `verify_data.py`, `verify_chatter.py`, `verify_driver.py`, `verify_rowval.py`, `verify_blockloss.py`, `verify_firstfar.py`.
- Output: `solution/runs_local/verify_*.log` and `verify_*.json`.

All commands were run from `solution` with `../.venv/Scripts/python.exe -W ignore`.

## Claim 5 – reproduction: CONFIRMED
Commands:
- `driver_mode.py ds1_unmanaged 2 '[{"p":3.0,"c":0.02,"slack":20.0,"match":6,"drop":0.06}]'`
  - Total **72.47**: pace 44.92, energy 25.00, ergonomics 2.55.
  - 348 events, F1 0.364, 11.3 blocks per lap.
- `driver_mode.py ds5_time_optimal 2 '[{"p":2.6,"c":0.02,"slack":20.0,"match":6,"drop":9.9}]'`
  - Total **68.78**: pace 45.00, energy 20.79, ergonomics 2.99.
  - 296 events, F1 0.428, 10.0 blocks per lap.
- Logs: `runs_local/verify_repro_ds1.log`, `verify_repro_ds5.log`.

Side effect: these runs created two new files, `runs_local/driver_mode_ds1.json` and `driver_mode_ds5.json`, through the CLI's append-mode write.

Minor defect, `driver_mode.py:103`: `json.dump(..., open(..., "a"))` appends one JSON list per run, so the file becomes concatenated lists. `json.load("runs_local/driver_mode_ds1_ds5.json")` now fails with "Extra data: line 1 column 17933". The scores are not affected; any reader of that file is.

## Claim 1 – driver_mode is causal, and no state is carried between passes: CONFIRMED
Command: `verify_driver.py ds1_unmanaged '<cfg above>'`, and the same for ds5 (logs `runs_local/verify_driver_ds1.log`, `verify_driver_ds5.log`).

- **Step calls.** `evaluate_scenario` runs the never-cue pass with its own lambda and then the strategy pass. I patched `simulate_trace`: the strategy's step function is called exactly 13,750 times per stint, once per row. `len(S["cues"])` is 13,750, so `S["cues"][-len(df):]` takes the whole list. That slice is harmless.
- **Same job twice in one process.** The cue arrays are identical (72.47 and 72.47; 68.78 and 68.78). Each run loads a fresh cand_v10 module, so the policy starts fresh.
- **Perturbation test.** I randomised throttle, brake, bus current and logged speed on every row after N, keeping lap number and distance. The cue on rows 0..N stayed identical while 4,274–4,789 later rows changed. Cut points tested, on both ds1 and ds5:

  | N | Position |
  |---|---|
  | 4966 | last row of lap 8, 993.84 m |
  | 4967 | first row of lap 9, 1.57 m |
  | 5117 | mid lap 9, 274 m |

- **Whole-file values.** The only one used is `laps = df.lap.max()` in `fv`. It equals the `total_laps` that the scorer puts in every telemetry packet, so it leaks nothing.
- **Copy check.** My instrumented copy `run_copy` gives a cue array identical to `driver_mode.run`'s on both stints. That is what makes the instrumented numbers below valid.

## Claim 2 – viterbi_exact charges what the scorer charges
**As a function: CONFIRMED.** Command: `verify_chatter.py ds1_unmanaged` (log `runs_local/verify_chatter_ds1.log`).

- **Brute force.** 400 random instances with n = 5..12, random values, c in [0, 1.5] and random far rows. The DP's result was never below the exhaustive optimum (worst gap 0.0).
- **Against the scorer.** I compared the scorer's `chatter_events`, my own re-implementation of test.py 237-245, and the DP's cost model on 9 arrays:
  - random run-structured cues;
  - switches exactly on the first row beyond 90 m;
  - switches on the first near row after a far run;
  - flicker in the last approach;
  - whole-stint and per-lap Viterbi plans.

  My counter equals the scorer on all 9 (for example 1507/1507, 247/247, 0/0).
- **Where the DP and the scorer differ.** The DP charges more by exactly the switches beyond 2 in the final approach (1, 6 and 17 events), because the scorer never books the last approach. That makes the DP conservative.
- **Switch on the first far row.** Test `verify_firstfar.py` (log `runs_local/verify_firstfar.log`): 10 approaches, each with three near switches and then a switch exactly on the first row beyond 90 m. Scorer, own counter and DP cost model all give 10 events, i.e. 1 per approach, so that switch is free and not counted as a 4th.
- The `switch_on_first_far` vectors in `verify_chatter.py` (0 events) cannot discriminate this on their own, because each approach has at most two switches. The evidence for the counting rule in general is the random run-structured arrays (1507 / 1507) plus the brute force.

**As used per lap in driver_mode: REFUTED (defect A).** At every lap's first row the distance to the next brake is 26–27 m (`verify_data.py`), so all 21 of 21 lap changes fall inside an approach.

- `driver_mode.plan` (lines 33-37) runs `viterbi_exact` on one lap's rows, starting from cue 0 and count 0 at 0 m.
- The seam approach is therefore split into a lap-end part and a lap-start part. Each part gets 2 free switches, and the cue state carried in from the previous lap is ignored.
- Hindsight test on ds1, per-lap plans joined into one stint:

  | p | c | Events the DP assumed | Events the scorer counted |
  |---|---|---|---|
  | 3.0 | 0.020 | 235 | 276 |
  | 2.6 | 0.045 | 93 | 134 |

  That is 41 events more in both cases, about 2 per seam.
- At c = 0.045 the difference is 8·41/176 = 1.86 chatter points: the planner believes it has earned 3.77 points and actually gets 1.91.
- In the reported driver runs, the 21 seam approaches (out of 67) carry 93 of the 348 events on ds1 and 71 of 296 on ds5. The plans' own assumed costs sum to 241 and 200. That gap also includes replay drift.
- **Effect on the reported 72.47 / 68.78: none.** Both runs are above the 176-event budget, so their chatter score is 0 whatever the count, and ergonomics is 7 × F1.
- **It matters** for any setting that aims for fewer than 176 events.
- **Fix direction:** cut each lap's planning window at a far row rather than at 0 m.

Latent risk, found by reading the code and not triggered in any run:
- If a block were on at a lap change, `S["cur"]` would keep the previous lap's end b (about 990 m) while d restarts at 0. Neither `d > b` nor `d > b + slack` could then fire until the end of the next lap, and only `drop` could end the block. With ds5's `drop` 9.9 that would leave the cue on for a whole lap.
- Measured: 0 lap changes with a block carried over, 0 blocks spanning a lap change, longest block 56 rows (ds1) / 62 rows (ds5).

## Claim 3 – hb.score scores exactly the array it is given; block statistics: CONFIRMED (one minor point)
- Across all 9 arrays: 13,750 step calls per pass, and the trace's `lift_cue` equals the input array, so there is no shift by one.
- Blocks per lap, median block length and median gap are identical to an independent loop implementation.
- **Row period.** The logged `time_s` step is exactly 0.1000 s. The never-cue simulated time per row is 0.1035 s on ds1 and 0.1034 s on ds5 and ds2, so the 0.1035 constant is the never-cue mean.
- **Minor point.** Block durations summed from the trace's real `time_s` are 2–6 % shorter than rows × 0.1035:

  | Cue | Rows × 0.1035 | Trace time |
  |---|---|---|
  | driver ds1 | 1.656 s | 1.577 s |
  | driver ds5 | 2.173 s | 2.119 s |
  | whole-stint Viterbi | 2.070 s | 1.979 s |

  The reported medians are therefore slightly long, and the "< 0.5 s" counts slightly low. It is cosmetic.

## Claim 4 – row values: sign and units CONFIRMED; two defects (B, C)
**Sign, units and forcing.** Command: `verify_rowval.py ds1_unmanaged`, 24 experiments, each with one cued acting row against never-cue (log `runs_local/verify_rowval_ds1.log`).
- Save is in % SoC on the 22-lap scale; loss is in seconds on the same scale and positive means time lost.
- The sign of the loss agreed on 24 of 24 rows. Median actual/predicted ratio for positive losses: 1.07.
- Save median ratio is 1.02, but individual rows range from about 0 to 1.76. Row 2145 has a slightly negative actual save, and rows 10980 and 12851 are near zero against predicted 0.0008–0.0015 %.
- Negative losses are real: 12 rows were predicted negative and none of them actually lost time. They occur on 14 % of acting rows, where the car is faster than the reference speed.
- `values()` is consistent with this: save + f1v − p·loss on acting rows, f1v otherwise.
- `record(forced=cue)` really plays the forced cue: the trace equals the input over 13,750 calls. Its save column is identical to the one inside `driver_mode` (largest difference 0.0).

**Defect B: cand_v10 calibrates on its own cue, not the played one.**
- Where: `cand_v10.py` 940-955 (k_pow calibration). It uses the policy's `prev_coast` / `prev_out`, which come from the policy's own output, not the cue that `driver_mode` or `record(forced=...)` actually plays.
- Lines 964-976 (rebuilt logged speed) use the same flag, so `ref_now` can be affected too. That half is code reading only: the mean `ref_now` error on acting rows under the played cue is 0.150 m/s (ds1) / 0.095 m/s (ds5), but I did not measure it under the policy's own cue for comparison.
- Failure: rows the player coasts while the policy's cue was off are calibrated as if power had been drawn. That happened on 423 rows (ds1) and 573 rows (ds5), and it pulls `k_pow` down.

| Measure | ds1 | ds5 |
|---|---|---|
| Estimated / booked energy on acting rows, under the played cue | 0.918 | 0.923 |
| Same, under the policy's own cue | 0.992 | 1.000 |
| `k_pow` median, played / own cue | 0.869 / 0.962 | 0.915 / 0.976 |
| Predicted save over coasted rows | 23.08 % | 18.99 % |
| Actual SoC gain | 25.13 % | 20.79 % |

- Measured effect: a research variant that tells the policy the played cue after each step brings the energy ratio back to 0.992 / 1.001. At the same price p the score drops: ds1 72.47 → 71.67, ds5 68.78 → 68.25. p was picked from a grid with the biased values and was not re-tuned.
- So the bias does not inflate the reported numbers; the grid price already compensates for it.
- The same bias applies to hind_blocks2/3 pass 2-3, which record with a forced cue.

**Defect C: block time loss is not additive (measured).**
- Command: `verify_blockloss.py ds1_unmanaged K`, 10 random blocks of K consecutive acting rows, each played alone against never-cue.
- Logs: `runs_local/verify_blockloss_ds1.log` (K=15), `verify_blockloss_ds1_K5.log`, `verify_blockloss_ds1_K30.log`.

  | K | Actual time lost | Sum of loss, never-cue record | Sum of loss, forced record (what the planners use) | Actual SoC saved | Save, never-cue / forced |
  |---|---|---|---|---|---|
  | 5 | 0.876 s | 0.528 s (60 %) | 0.563 s (64 %) | 0.816 % | 0.819 / 0.801 % |
  | 15 | 3.247 s | 1.722 s (53 %) | 2.229 s (69 %) | 2.078 % | 2.078 / 1.953 % |
  | 30 | 5.783 s | 3.185 s (55 %) | 5.183 s (90 %) | 4.081 % | 4.091 / 3.537 % |

- Save adds up correctly. Its shortfall in the forced record grows with K (98 → 94 → 87 %), which is defect B again.
- Time loss is under-counted already at 5 rows. The per-block spread is wide: in the K=15 run, three late-stint blocks have a forced prediction close to or above the actual loss (rows 11054, 11065, 13431), and the blocks at rows 11054 and 11065 overlap.
- **Likely cause (from reading the code, not measured).** `_rowval`'s `geo` term (cand_v10.py 684-689) assumes the speed deficit from a lifted row decays at 0.75 per row afterwards, i.e. that the following rows are not coasted. The forced-record ratio improving with K fits only partly, so I have not isolated the mechanism.
- **In the reported driver runs**, the summed loss over coasted rows is −1.42 s (ds1) and −0.71 s (ds5), while the actual time delta is +3.05 s and +3.00 s. That gap also contains selection: the planner picks rows whose estimated loss is low, and 14 % of acting rows have a negative loss. It is not all defect C.
- **Consequence.** The planners, including viterbi_exact's additive objective, underprice multi-row blocks. The per-stint p grid (p = 3.0 / 2.6) absorbs part of this. The reported scores are still official numbers.

## Not checked
- Stints other than ds1 and ds5 for `driver_mode`; ds2 only for the data facts.
- How much a seam-aware planner, or re-tuned p after fixing B, would score.
- Defect C on ds5.
- The exact mechanism of defect C.
