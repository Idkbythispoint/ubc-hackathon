# Agent "audit": what score the submission still leaves on the table

Second opinion on what `solution/team_submission.py` (official 76.92) still leaves unscored. Every number below was measured with the exact command given, run from `solution/` with `../.venv/Scripts/python.exe -W ignore`. `fastsim` is the project's re-implementation of `test.py`; it reproduces the submission exactly (80.441 / 80.431 on ds2 / ds4, the same as `pub_detail.py`). Scores labelled "official" come from `test.py`'s own `evaluate_scenario`, through `pub_grid2.py`, `pub_detail.py` or `hind_blocks2.score` (`audit_official.py`).

Disclosure: `pub_detail.py` ran with its built-in 5 workers, as the task asked me to run it; every other run used 4 workers or fewer.

**Weights.** `test.py` line 63 gives ds4 a weight of **1.2**, not the 1.0 in the task text, so the weights are 1.0 / 1.0 / 1.2 / 1.2 / 1.1 (sum 5.5). Only these weights reproduce 76.92, and all weighted figures here use them.

**Bottom line.** There is no adoptable lever above +0.05 weighted.
- **Pulse stints (ds2, ds4):** the best hindsight plan I found scores 80.91 on each (official), against 80.44 / 80.43. That is +0.19 weighted, and none of it applies to the hidden stint (low-charge, so it runs in row mode).
- **Low-charge stints (row mode):** everything I could find there is at most +0.02 per stint.
- **Only candidate change:** `pl_dt` 3.0. It gains +0.03 weighted on the public files but is null on generated stints.

## Baseline (`pub_detail.py`)
| stint | total | time lost (s) | final SoC (no cue -> sub) | events | F1 |
|---|---|---|---|---|---|
| ds1 | 73.65 | 1.29 | -1.84 -> 23.63 | 1647 | 0.522 |
| ds2 | 80.44 | 2.96 | 29.81 -> 37.56 | 0 | 0.349 |
| ds3 | 75.49 | 2.72 | 28.02 -> 47.23 | 1758 | 0.784 |
| ds4 | 80.43 | 2.88 | 29.78 -> 37.44 | 0 | 0.347 |
| ds5 | 74.40 | 2.02 | -2.39 -> 23.44 | 2203 | 0.628 |

Track facts used below (`audit_track.py`):
- **Window coverage:** the lift window covers about 785 of the lap's 994 m, because `dist_to_next_brake_m` inside a braking zone is the distance to the *next* zone.
- **Far rows** (beyond 90 m): 133-145, 560-587 and 926-932 m, which give three approaches per lap.
- **Submission's switch use** (`audit_sw.py`, ds2 and ds4): of the 65 approaches counted (the ones that touch the stint start or end are skipped), 64 use exactly 2 counted switches. The remaining one (930 m) uses 1 and ends with the cue on. In none of them is the cue on at the far row before the approach.

## Ranked findings (measured weighted gain, test.py weights)

| # | idea and mechanism | how measured | ds1 | ds2 | ds3 | ds4 | ds5 | weighted | adoptable? |
|---|---|---|---|---|---|---|---|---|---|
| 1 | **Up to 3 cue blocks per approach, using the free switches on far rows** (a block whose ON is on the far row before the approach, or whose OFF is on the far row after it, saves a counted switch), placed with hindsight | `audit_multi.py ds2 3 3`, `audit_multi.py ds4 3 3`: exact local dynamics per candidate block, a DP per approach with the scorer's switch rule (0.045 per event beyond 2), time price gridded. Re-scored officially: `audit_official.py runs_local/audit_multi_ds2_K2_c0.045.npy runs_local/audit_multi_ds4_K2_c0.045.npy` gives 80.91 / 80.91, 0 events, F1 0.416 | - | **+0.473** (80.914, dt 2.36) | - | **+0.481** (80.912, dt 2.59) | - | **+0.19** | **no, best hindsight plan found** |
| 1a | ... of which the anchored second block (K=2 against the best single block per approach, K=1: 80.773 / 80.825) | same runs; the cruder `audit_anchor.py ds2 3` / `ds4 3` gives single 80.80 / 80.82 and pair 80.89 / 80.95 | - | +0.09 to +0.14 (two tools) | - | +0.09 to +0.13 | - | about +0.04 to +0.05 | hindsight |
| 1b | ... with a third block allowed (K=3) | same runs | - | +0.000 vs K=2 | - | +0.000 | - | 0 | - |
| 2 | **`pl_dt` 3.0** (pulse-mode time target 2.8 -> 3.0 s) | `pub_grid2.py cand_audit.py '[{"pl_dt": 2.9}, {"pl_dt": 3.0}]' 4 --all` (official) | 0.00 | +0.12 | -0.01 | +0.06 | 0.00 | **+0.033** (sum 423.21 vs 423.03) | **not as is**, see below |
| 3 | **Free rows re-chosen with hindsight on pulse stints**: the cue is kept on every acting row and re-chosen on rows where it acts on nothing (exact-chatter Viterbi, linearised F1). Time and energy cannot change. | `audit_free.py ds2,ds4` | - | +0.129 (0 events) | - | +0.139 (0 events) | - | +0.054 | no, hindsight |
| 4 | **Merge pulse onto a far row** + **end block**, applied to the submission's own cue with a short lookahead. Far-on: if only no-effect rows come before the approach's first ON, the ON moves to the far row (free). End block: the saved switch then lights the final lift run before the next far row (free OFF). The submission's pulses stay where they are. | `audit_merge.py` | - | far-on alone -0.061; with end block **+0.061** | - | -0.064; **+0.057** | - | +0.024 | not built (this one rule, with lookahead) |
| 5 | **End of stint**: test.py never books the switches after the last far row (57 rows, lap 22 from 932 m). Light every free window row there. | `audit_tail.py` | 0.000 | +0.010 | 0.000 | +0.010 | 0.000 | +0.004 | not worth it |
| 6 | **Row mode, free non-window rows**: drop the light on no-effect rows outside the window once the chatter budget is spent (knob `audit_rowfree` in `cand_audit.py`). | `pub_grid2.py cand_audit.py '[{}, {"audit_rowfree": true}]' 4 --all` (official); hindsight `audit_free.py ds1,ds3,ds5 zero` | 0.00 (hind +0.01) | 0.00 | 0.00 (hind +0.02) | 0.00 | 0.00 (hind +0.02) | 0.00 (hind about +0.01) | no: none of these rows falls under the knob (see note) |
| 7 | **Spending chatter events on pulse stints** (extra blocks at 0.045 per event) | `audit_multi.py` K=2/3 at c = 0.045 and `audit_free.py ds2,ds4` at 0.5x / 1x / 2x switch cost: every optimum uses 0 events | - | 0 | - | 0 | - | 0 | closed (confirms the diary's 4.60 estimate by measurement) |
| 8 | **"Time-gain" rows** (see notes) cued everywhere on top of the submission | `audit_neg.py` | -0.01 | **-7.48** (dt 2.96 -> 0.96 s, 473 events) | - | **-7.46** (dt 2.88 -> 0.36 s, 692 events) | 0.00 | -2.99 | no |

### Notes on the findings

**1. Multi-block hindsight.** Same order as the earlier `hind_pulse.py` ceiling (80.8-81.0), but now with the free far-row switches and up to 3 blocks. The anchored second block adds about +0.09 to +0.14 per pulse stint over one block per approach; paid events never help.
- These are hindsight plans with a time price picked from a grid per stint. The best plans leave 0.4-0.6 s of the free 3 s unused, so 80.91 is the best plan found, not a proven ceiling.
- No causal planner was built. The only causal-style rule I scored is finding 4.
- None of this reaches the hidden stint (low-charge, row mode).

**2. `pl_dt` 3.0.** The public gain is controller path-dependence, not a clean time trade (`audit_pldt.py`, fastsim):

| `pl_dt` | ds2 total / dt (s) | ds4 total / dt (s) |
|---|---|---|
| 2.8 (shipped) | 80.441 / 2.964 | 80.431 / 2.883 |
| 2.9 | 80.439 / 2.967 | 80.413 / 2.903 |
| 3.0 | 80.558 / 2.823 | 80.495 / 2.869 |
| 3.1 | 80.563 / 2.973 | 80.514 / 2.945 |

- At 3.0, ds2 uses *less* time than at 2.8 yet scores more, and the response is not monotone.
- Generated stints: `PG_PRIORITY=normal paired_gen.py 60 7310000 mix '{"sub": {"path": "cand_audit.py"}, "pldt30": {"path": "cand_audit.py", "pl_dt": 3.0}}' runs_local/audit_pg_pldt.json 4`.

| subset | n | difference vs submission | other |
|---|---|---|---|
| all | 60 | +0.0015 ± 0.0085 | 0 gate failures; stints with dt > 3 s: 28 -> 32 |
| pulse stints | 15 | +0.048 ± 0.019 | |
| row stints | 45 | -0.014 ± 0.008 | 8 of 45 differ; endgame -0.010 ± 0.007 |

- Net zero, and slightly negative on the hidden-like kind.

**3. Free rows with hindsight.** These are gains with 0 events, from re-arranging which no-effect rows are lit (`audit_free2.py ds2`): TP 1860 -> 2087, FP 804 -> 1275. Net change: +399 lit brake rows, +227 lit free window rows. False positives are cheap: at the submission's point (TP 1860, FP 804, 8005 window rows), the linearised F1 values one true positive at about 4.7 false positives.

**6. Row mode.** On ds1, ds3 and ds5 there are 22 / 41 / 41 lit no-effect rows outside the window, all lit while row mode is still off (`audit_fpwhy.py`). The first twelve of them are stint rows 45-57.
- ds1: all 22 are "hold".
- ds3 and ds5: 37 are "hold" and 4 are "lift".
- The knob only acts once row mode is on, so it changes nothing.

**8. Time-gain rows.** Mechanism: on acting rows where the simulated car is well above the logged speed (logged speed falling while throttle > 5 %), coasting slows the car less than the scorer's 0.75 / 0.25 blend. The lift therefore *gains* time and saves energy.
- Where: on lap 5 of ds2 these sit at part-throttle corner exits right after braking (`audit_where.py ds2 runs_local/audit_dp_ds2_p0.600_c0.045_it1.npy 5`).
- How many: 1234 such rows on ds2 (1083 in the window), 667 of them uncued, in 245 short runs (about 2.7 rows each).
- Row mode already takes almost all of them (39 uncued on ds1, 5 on ds5).
- On pulse stints they would free 2.0-2.5 s, but they are too scattered to take within 2 switches per approach. Hindsight with zero events (`audit_dp.py ds2 '[0.3,0.6,1.2,2.4,4.8,9.6]' '[0.045]' 4`) reaches dt -2.76 s, i.e. faster than never-cue, but only at F1 1.82 (total 79.82). Its best total is 80.54 (p 0.3, pass 2).
- The exact block search of finding 1 includes these rows inside its candidate blocks, so their value is already in its 80.91.

## Checks that closed an idea (measured, no gain)
- **`lam_e` (does energy count?)** (`audit_checks.py`): 0 from lap 2 on ds2 and ds4, so pulse mode does not spend time on energy that scores nothing there. On ds3 it is 1 for laps 1-9, the known ds3 case.
- **Speed-ratio clamp 0.75 .. 1.10** (`audit_clamp.py`): almost never active.
  - No-cue run: above 1.10 on 5 acting rows (49 on ds4), below 0.75 on 0.
  - Submission, above 1.10: ds1 304, ds3 209, ds5 318 (all cued); ds2 171 (166 cued), ds4 189 (162 cued).
  - Submission, below 0.75: 4-69 rows.
  - Minimum logged speed is 4.8-5.3 m/s, so the 1 m/s floor never bites.
- **Logged energy step vs logged power** (`audit_de.py`, `audit_quant.py`): the booked step matches power x 0.1 s (sd about 1.5 kW; it comes from the counter's 4 decimals, 0.0001 kWh = 3.6 kW per row). The residual has lag-1 correlation -0.38 to -0.54. Size estimate: mean |residual| x coasted rows = 1.77 % SoC (ds1) and 1.45 % (ds5).
- **Energy rule when never-cue finishes at or above 25 %:** already used (energy full on ds2/ds3/ds4 whatever the cue). No further lever, since a cue can only raise the final SoC.
- **Normalisation by laps:** all five public stints end in lap 22 (`audit_tail.py`), so scale 1. It cannot be influenced by the strategy.
- **Row 0 energy booking:** already used (`first_row_cue`).

## Not tested (no measurement of a strategy)
- **A causal multi-block planner for pulse stints** (finding 1). Its prize is at most the +0.19 weighted found in hindsight, and it does not touch the hidden stint.
- **`pl_dt` 3.0 only while row mode was never entered.** It might keep the +0.05 per pulse stint without the row-stint cost; needs a paired generated test.
- **Using the residual of the quantised energy counter.** The strategy cannot see the logged power, only the logged current plus a voltage it computes itself. I did not measure how accurate its power estimate is. On row-mode stints, saved energy would only convert into time and then F1.

## Files (all new, in `solution/`)
- **Analysis scripts:** `audit_track.py`, `audit_free.py`, `audit_free2.py`, `audit_tail.py`, `audit_anchor.py`, `audit_multi.py`, `audit_dp.py`, `audit_where.py`, `audit_neg.py`, `audit_checks.py`, `audit_clamp.py`, `audit_de.py`, `audit_quant.py`, `audit_merge.py`, `audit_sw.py`, `audit_fpwhy.py`, `audit_official.py`, `audit_pldt.py`.
- **`cand_audit.py`:** a copy of `team_submission.py` plus one knob, `audit_rowfree` (default False). With `{}` it reproduces the submission exactly (official 73.65 / 80.44 / 75.49 / 80.43 / 74.40, sum 423.03).
- **Outputs:**
  - `runs_local/audit_anchor_ds{2,4}.out`, `audit_multi_ds{2,4}.out`
  - cue arrays: `runs_local/audit_multi_*.npy`, `audit_anchor_*.npy`, `audit_dp_*.npy`
  - paired test: `runs_local/audit_pg_pldt.json`
- Nothing else was modified.
