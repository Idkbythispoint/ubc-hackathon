# Agent "human": human-in-the-loop evaluation of the lift cue

**This is not the official score.** test.py assumes the driver follows the dash light instantly and perfectly. `solution/human_sim.py` puts a simulated human between the light and the car. Every number here was measured with the commands listed; nothing is estimated.

## Result in short

### Researched levels: five public stints, 10 human seeds each, pedal off

Source: `runs_local/human_pub_new.json`; full tables in `runs_local/human_pub_new_tables.md`. The table shows the weighted public score (weights 1.0 / 1.0 / 1.2 / 1.2 / 1.1) and per-stint means.

| strategy | level | ds1 | ds2 | ds3 | ds4 | ds5 | weighted | vs perfect | gate fails | lowest V | mean dt | mean saved |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| submission | perfect (= official) | 73.65 | 80.44 | 75.49 | 80.43 | 74.40 | **76.92** | 0 | 0 | 427.76 | 2.38 s | 17.18 % |
| submission | good | 45.63 | 75.14 | 50.43 | 75.16 | 45.89 | **58.54** | −18.38 | 0 / 50 | 431.88 | 15.32 s | 21.37 % |
| submission | typical | 41.47 | 72.13 | 51.05 | 72.26 | 33.29 | **54.22** | −22.70 | 0 / 50 | 432.08 | 18.13 s | 21.50 % |
| submission | tired | 28.41 | 68.69 | 45.73 | 68.70 | 28.96 | **48.41** | −28.50 | 0 / 50 | 433.87 | 22.90 s | 22.89 % |
| driver_mode_v2 (live) | perfect (= official) | 72.61 | 80.02 | 73.71 | 80.04 | 70.22 | **75.34** | 0 | 0 | 423.62 | 2.49 s | 15.50 % |
| driver_mode_v2 (live) | good | 64.65 | 76.50 | 67.02 | 76.64 | 64.01 | **69.81** | −5.53 | 0 / 50 | 425.01 | 6.90 s | 17.02 % |
| driver_mode_v2 (live) | typical | 56.59 | 73.80 | 62.46 | 73.57 | 56.29 | **64.64** | −10.70 | 0 / 50 | 426.35 | 10.55 s | 17.96 % |
| driver_mode_v2 (live) | tired | 45.39 | 69.28 | 56.25 | 69.29 | 44.53 | **57.15** | −18.19 | 0 / 50 | 428.03 | 15.63 s | 20.29 % |

**How much human error costs:**
- With a real driver, driver_mode_v2 beats the submission at every human level: 69.81 vs 58.54 (good), 64.64 vs 54.22 (typical), 57.15 vs 48.41 (tired). With the perfect driver the submission is ahead, 76.92 vs 75.34.
- **The loss is almost all pace.**
  - The researched release delay (0.35–0.70 s) is longer than the lift delay, and the minimum lift is 0.25–0.5 s. So every lift is longer than displayed, and shifted later.
  - Mean dt goes from +2.4 s to +15 to 23 s for the submission and +7 to 16 s for v2. It is worst on ds1 and ds5, where the submission shows 0.3 s blocks 38 to 48 times a lap.
  - More energy is saved (higher "saved", higher lowest V), but energy is already capped at 25 on most stints.
  - Only 40–67 % of the submission's displayed coast rows are coasted on ds1/ds3/ds5, against 63–90 % for v2.
- **Gates:** 0 failures in all 300 human runs (soc, volt and power).
  - The lowest bus voltage at any level is 425.0 V or more, more than 33 V above 392 V. Under these levels it is higher than with the perfect driver, because the lifts are longer.
  - No protective (derate / limp / shield / keep) cue was displayed on any public stint, so a missed protective cue could not happen there.
- **Generated stints:** with the perfect driver (100 stints, kind mix, 53 low-charge), the submission scores 74.076 (low-charge 72.476) and v2 snapshot 70.269 (low-charge 67.664). There are 0 gate failures and the lowest V is 399.42 / 400.81 (`runs_local/human_gen_perfect.json`).
  - The typical-level generated run, with the researched levels, sub and v2 snapshot and 3 human seeds (not 10, for time), was **still running when this was written**: `runs_local/human_gen_typical.json`, log `.out`.
  - Tables: `../.venv/Scripts/python.exe -W ignore human_report.py runs_local/human_pub_new.json runs_local/human_gen_perfect.json,runs_local/human_gen_typical.json`. That run also answers the voltage question on near-empty stints, where protective cues fire. **Not yet verified.**
- **v2live equals the v2 snapshot at perfect.** The live driver_mode_v2.py (md5 0a2931b3…, unchanged from the start to the end of the run) gives exactly the same perfect-driver totals as the 01:35 snapshot on all five stints.

### First-pass levels and the one-at-a-time sweeps

These were run before the researched levels arrived (`runs_local/human_pub.json`, 1332 runs, 0 gate failures).

The first-pass levels and the one-at-a-time sweeps are in `runs_local/human_pub.json`, 1332 runs with 0 gate failures. Their weighted public score (weights 1.0 / 1.0 / 1.2 / 1.2 / 1.1):

| strategy | perfect (= official) | delay 0.2 s | 0.4 s | 0.6 s | 0.8 s | miss 5 % | 10 % | 20 % | 30 % |
|---|---|---|---|---|---|---|---|---|---|
| submission (team_submission.py) | 76.92 | 64.08 | 57.24 | 51.59 | 47.94 | 76.45 | 75.83 | 74.08 | 72.59 |
| driver_mode_v2 (snapshot) | 75.34 | 73.21 | 67.84 | 60.37 | 52.36 | 75.02 | 74.61 | 73.71 | 72.42 |
| dm_edges (ds1 / ds5 only, weights 1.0 / 1.1) | 71.82 | 66.60 | 59.60 | 50.09 | 40.15 | 71.16 | 70.11 | 68.28 | 65.95 |

- **Delay is what costs points; misses cost little.**
  - A 0.2 s reaction delay takes the submission from 76.92 to 64.08 (−12.8). The cause is its 0.3 s flicker blocks on ds1, ds3 and ds5: with a delay, most of the coast lands on the wrong rows.
    - Only 41–63 % of its displayed coast rows are actually coasted at the first-pass levels.
    - dt rises from +1.3 to +13 to 18 s, and pace falls from 45 to 20–30.
  - driver_mode_v2 loses only −2.1 at 0.2 s. It has few long blocks, so a delay only trims the ends.
  - At 0.6 to 0.8 s both collapse, because the delay becomes a large share of the 1.9–2.1 s blocks.
- **Misses** cost −0.3 to −4.3 at 5–30 %. They save less energy, but they also lose less time.
- **Voltage:** missed blocks lower the lowest bus voltage. At miss 30 % it falls from 427.8 to 414.5 V for the submission and from 423.6 to 415.3 V for v2. On public stints that still leaves 22 V or more above 392 V. No protective (derate / limp / shield) cue fired on any public stint, so the "missed derate" risk cannot show up there. The generated-stint check is in its section below.

## Human model (human_sim.py)

**Two cue streams:**
- **Displayed cue:** the strategy's `lift_cue`. It is scored for chatter events and lift-window F1 exactly as in test.py.
- **Applied action:** what the driver does. It drives the physics, so pace, energy, voltage, SoC and the gates follow it. The car coasts only when applied = 1, logged throttle > 5 % and brake ≤ 1 %, as in test.py.

**Parameters**, per stint, in the `LEVELS` / `SWEEPS` dicts at the top of `human_sim.py`. They can be replaced without code changes from a JSON file (`--levels=file.json` or the env var `HUMAN_LEVELS`):
- `m_on`, `s_on`: reaction delay on lift. Per displayed block, d_on ~ Normal(m_on, s_on), clipped at ≥ 0.1 s.
- `m_off`, `s_off`: reaction delay on release, the same way. A mean and sd that are both 0 give exactly 0 delay, with no clip.
- Delays are counted in rows of the 0.1 s logged clock: k = round(d / 0.1), using Python's round.
  - Note: 0.25 s becomes 2 rows and 0.35 s becomes 3 rows, because 0.25/0.1 = 2.4999… in floating point.
- `q`: probability that a whole displayed block is ignored.
- `t_min`: shortest lift, n_min = round(t_min / 0.1) rows.

**Exact rule.** A displayed block on rows [s, e] (e = last lit row) that is not missed makes the driver lift on rows [s + k_on, max(e + k_off, s + k_on + n_min − 1)], inclusive.
- A block that ends before the driver reacts still gives a lift of at least n_min rows.
- Overlapping lifts merge (union). Rows past the end of the stint are dropped.

**Randomness:**
- One generator per (stint, seed): `numpy.default_rng([0 public / 1 generated, stint id, seed])`.
- At every displayed 0→1 switch there are three draws in a fixed order: u (miss if u < q), z_on, z_off. All three are always drawn.
- So the same seed gives the same draws at every level (common random numbers). The strategy is closed-loop, though, so the blocks it shows differ between levels.
- Normal, not the shifted log-normal the research suggests. The Driver model was kept as is on instruction.

**Pedal feedback:** `pedal=False` is the default.
- With `pedal=True` the packet gets one extra key, `driver_lift` = the applied action on the current row.
- With delays ≥ 1 row it depends only on earlier cues, so it is known before `step()`. run() checks this: `pre_mismatch` was 0 in every human-mode parity run.
- With a zero delay (perfect, misses-only), the key carries the previous row's action.
- With `pedal=False` the packet has exactly test.py's 14 keys and values. The parity proof records the keys test.py sent.
- None of the measured strategies reads `driver_lift`, so pedal on and off give identical results; this was checked on all 12 strategy × stint combinations at "typical" seed 0. **The pedal switch only matters for a strategy that reads the key**, and none exists yet.

**Diagnostics per run** (`human` dict):
- blocks shown / missed / followed (not missed and ≥ 1 applied row) / effective (≥ 1 coasting row);
- displayed coast-eligible rows that were applied;
- protective blocks (cue_reason derate / limp / shield / keep), how many of them were missed, and their coast rows not applied;
- the row, lap, displayed and applied cue, and reason at the lowest voltage;
- `pre_mismatch`.

## API

```python
import human_sim as hs
sc = hs.public()["ds1_unmanaged"]          # or hs.generated(5400002)
r = hs.evaluate(sc, "sub", "typical", seed=3, pedal=False, gen_stint=False)   # strategies: sub, v2 (snapshot), v2live, dme
# r: total (rounded like test.py), total_raw, pace, energy, chatter, f1pts, f1, events, dt, saved (SoC % pts vs no-cue),
#    soc, base_soc, min_v, max_p, fails, official (test.py ScenarioResult fields), human (diagnostics)
st = hs.run(sc, hs.track(), step_fn=my_step, human=hs.load_levels()["tired"], rng=np.random.default_rng(1), pedal=True, record=True)
r = hs.score(st, hs.baseline(sc, hs.track()))
```

For generated stints, pass `ocv=fastsim.ocv` to run/baseline; evaluate does this when `gen_stint=True`.

## Parity proof: zero errors reproduce test.py exactly

`runs_local/human_parity.out` and `.json` record `ALL OK`. Command: `../.venv/Scripts/python.exe -W ignore human_parity.py`.

**Public stints.** test.py's own `evaluate_scenario` was run in-process (its plot function replaced by a no-op) against human_sim with the perfect driver, with pedal off and on. Compared with `==`:
- every rounded ScenarioResult field, except the failure text, rmse and step time;
- the per-row displayed cue;
- the raw stats: norm time, energy, final SoC, min V, max P, events and F1.

All 24 runs are identical:

| stint | submission (events, F1) | v2 snapshot | dm_edges copy |
|---|---|---|---|
| ds1 | 73.65 (1647, .522) | 72.61 (367, .373) | 72.59 (365, .370) |
| ds2 | 80.44 (0, .349) | 80.02 (14, .379) | - |
| ds3 | 75.49 (1758, .784) | 73.71 (172, .504) | - |
| ds4 | 80.43 (0, .347) | 80.04 (12, .369) | - |
| ds5 | 74.40 (2203, .628) | 70.22 (375, .450) | 71.12 (371, .449) |

**Other checks:**
- **dm_edges copy vs `dm_edges.run()` itself:** ds1 72.59, parts [45.00, 25.00, 2.59], 365 events, F1 .370; ds5 71.12, [45.00, 22.98, 3.14], 371, .449. Identical.
- **Generated stints 5400000–04 vs fastsim.run/score (sub and v2):** total, parts, events, F1, min V, dt, SoC and fails are all `==`. Totals: 73.4512 / 67.7239, 80.3809 / 80.1496, 74.6991 / 68.9952, 80.2092 / 76.7401, 74.4609 / 70.5303.
- **Typical seed 0, pedal on vs off:** identical on all 12 combinations, with pre_mismatch 0.

## Strategies measured

- **sub:** `team_submission.py`, loaded fresh per stint.
- **v2:** `human_dmv2_snapshot.py`, a frozen copy of `driver_mode_v2.py` taken at 01:35 (md5 cb2ff8e7…). That file was being edited, and it has changed since (md5 now 0a2931b3…).
- **v2live:** the live `driver_mode_v2.py`, used for the researched-level run. Its md5 at the start of that run is in `runs_local/human_pub_new_v2md5.txt`.
- **dme:** `human_dm_edges.py`, a line-for-line copy of dm_edges.py's step closure as a factory.
  - Settings `{"c":0.0,"nmax":12,"pmin":6,"min_on":6,"min_off":6,"maxb":12,"match":6,"mwin":150,"slack":10,"drop":9.9}`, with p 3.10 on ds1 and 2.40 on ds5.
  - It has a tuned price only for ds1 and ds5, so it is not run on ds2–4 or on generated stints.
  - It does not pass through cand_v10's protective cues.

## Commands (run from solution/)

```
../.venv/Scripts/python.exe -W ignore human_parity.py > runs_local/human_parity.out
../.venv/Scripts/python.exe -W ignore human_eval.py pub sub,v2,dme perfect,good,typical,tired,delay0.2,delay0.4,delay0.6,delay0.8,miss05,miss10,miss20,miss30 10 runs_local/human_pub.json 4
   (first-pass levels; in that file "good/typical/tired" = today's good_old/typical_old/tired_old; relabelled copy runs_local/human_pub_oldlevels.json)
../.venv/Scripts/python.exe -W ignore human_eval.py pub sub,v2live perfect,good,typical,tired 10 runs_local/human_pub_new.json 3      (researched levels)
../.venv/Scripts/python.exe -W ignore human_eval.py gen sub,v2 perfect 1 runs_local/human_gen_perfect.json 1 --n=100 --seed0=5400000
../.venv/Scripts/python.exe -W ignore human_report.py runs_local/human_pub_new.json [gen1.json,gen2.json]    (tables)
../.venv/Scripts/python.exe -W ignore human_sim.py pub <sub|v2|v2live|dme> <level> [seed] [--pedal]          (one-line check)
```

**Sweep definitions:**
- **delayX:** m_on = m_off = X, s_on = s_off = 0.1 s, q = 0, t_min = 0.3 s.
- **missXX:** zero delay, q = XX %, t_min = 0.
- **First-pass levels (`*_old`):** good 0.30/0.10, 0.25/0.10, q 5 %; typical 0.45/0.15, 0.35/0.10, q 10 %; tired 0.70/0.20, 0.50/0.15, q 20 %. t_min is 0.3 s for all three.
- **Researched levels** (runs_local/agent_research_human.md §1):

  | level | m_on / s_on | m_off / s_off | q | t_min |
  |---|---|---|---|---|
  | good | 0.30 / 0.06 | 0.35 / 0.08 | 1 % | 0.25 s |
  | typical | 0.45 / 0.10 | 0.50 / 0.12 | 3 % | 0.35 s |
  | tired | 0.60 / 0.18 | 0.70 / 0.22 | 7 % | 0.50 s |

## First-pass levels and sweeps, full tables (runs_local/human_pub_oldlevels_tables.md)

See that file for each strategy × level × stint. The detail table there lists only the perfect level; the per-stint detail is in `human_pub.json`.

## Not verified / limits

- **Generated stints under human error.** The researched "typical" run (100 stints × 3 seeds × sub and v2 snapshot) was still running at hand-off. The first-pass levels were never run on generated stints. So the voltage-gate risk from a missed or late protective cue on near-empty stints is **not yet measured**. On public stints no protective cue fires at all.
- **Seeds.** The task asked for 10 seeds on generated stints; only 3 are in the pending run, for time.
- **Driver model:**
  - Normal delays, not the log-normal suggested in the research.
  - Each 0.3 s flicker block of the submission is treated as an independent reaction. A real driver might instead average a flickering light; not modelled.
  - Release is tied to the light; a driver re-applying throttle at corner exit by feel is not modelled.
- **No strategy reads `driver_lift`.** So pedal on and pedal off are identical. This was checked bitwise on 12 runs; not re-run for every seed.
- **dm_edges** covers ds1 and ds5 only (no tuned price elsewhere), and was not rerun at the researched levels; only v2live and sub were.
- **Process.** One batch hit a transient out-of-memory error, because the PC was short of commit memory while other jobs ran. It was rerun with per-job retry; no job result in the JSON files came from a failed run.

## ADDENDUM (after hand-off): generated stints at the researched "typical" level — VOLTAGE GATE FAILS

`runs_local/human_gen_typical.json` (100 stints, seeds 5400000-099, kind mix, 3 human seeds, sub and v2 snapshot); tables `runs_local/human_gen_tables.md`.

| strategy | level | mean total | low-charge mean (53) | gate-fail runs | stints failing | lowest V | runs minV < 393 | mean dt |
|---|---|---|---|---|---|---|---|---|
| submission | perfect | 74.076 | 72.476 | 0 / 100 | 0 | 399.42 | 0 | 3.32 |
| submission | typical | 46.096 | 35.734 | **14 / 300 (all volt)** | 5 | **377.68** | 17 | 20.83 |
| v2 snapshot | perfect | 70.269 | 67.664 | 0 / 100 | 0 | 400.81 | 0 | 3.84 |
| v2 snapshot | typical | 56.920 | 50.026 | **14 / 300 (all volt)** | 5 | **380.50** | 15 | 12.22 |

- Paired typical − perfect: submission −27.98 ± 1.42 (low-charge −36.74), v2 −13.35 ± 1.09 (low-charge −17.64).
- All failures are on "endgame" (near-empty, high-IR) stints: sub 5400021/025/049/070/089, v2 5400019/021/025/049/089; mostly lap 22 (lap 18 on 5400089), every failing seed of those stints except 2.
- At the lowest-voltage row the light is ON and the driver has NOT lifted yet (cue 1, applied 0) in all 28 failures; reasons derate / shield / row / lift / plan. Missed protective blocks are 0-3 per run, so the **reaction delay on the protective cue**, not missed cues, breaks the 392 V gate: the strategies' derate fires assuming an instant lift, about 0.45 s too late for a human.
- Not checked: other levels (good / tired) on generated stints, 10 seeds.
