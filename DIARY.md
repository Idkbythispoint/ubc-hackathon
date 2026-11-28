# DIARY — BC Hacks FSAE EV lift-and-coast challenge

Step-by-step record of all work. Newest entries at the bottom. Dates are absolute.

---

## 2026-11-28 — Session 1

### 1. User request: "how well would a looped transformer do on this?" (link to HF Space dlouapre/looped-transformers)

- Read the article (David Louapre, "Looped Transformers: Thinking twice with the same weights", 25 Nov 2026) via its source file in the Space repo. Key points taken from it:
  - A looped transformer repeats a shared block of layers; depth of computation is decoupled from parameter count.
  - The author's toy experiments (~1M params, chain-following task): reach depends on layers *applied*, not stored; loops add no memorisation capacity (~2 bits/param regardless); at equal compute a non-looped model does as well.
  - Variable-loop training (random 1–6 passes) lets pass count be chosen at test time; a gate between passes keeps norms stable.
- Looked at the project folder. Contents: `readme_bc_hacks_fsae_ev_challenge.md`, `test.py` (official scorer), the challenge brief `.docx`, `Data for Algorithm/` (5 telemetry CSVs of 13,750 rows = 22 laps at 10 Hz, plus `track.csv`, 994 rows at 1 m), `Data for HID opperation/` (3 single-lap CSVs).
- Read the brief (unzipped `word/document.xml`). No ML restriction and no innovation criterion. Deliverables: strategy algorithm + physical/simulated driver interface.
- The scorer (`test.py`): `step(telemetry, track) -> {"lift_cue": 0|1}` at 10 Hz. Per scenario: pace 45 pts (full if ≤ +3 s vs no-cue run, zero at +33 s), energy 25 pts (SoC gain over the no-cue run capped at 25 points, or automatically full if the no-cue run already ends ≥ 25%), chatter 8 pts, spatial F1 7 pts. Hard gates (score 0): final SoC < 2%, terminal voltage < 392 V, power > 75 kW. Public weights 1.0/1.0/1.2/1.2/1.1; hidden 22-lap composite weight 2.5.
- `pandas` was not installed in the global Python (3.13.5). Made a throwaway venv in the session scratchpad with `uv` (numpy, pandas, matplotlib).
- Ran `test.py --public-only --data-dir "Data for Algorithm"` on simple strategies (official scorer numbers):

| Strategy | Weighted /85 | ds1 | ds2 | ds3 | ds4 | ds5 |
|---|---|---|---|---|---|---|
| never cue | 48.22 | FAIL (SoC −1.8%, 387 V) | 78.00 | 78.00 | 78.00 | FAIL (SoC −2.4%, 315 V) |
| cue 10–15 m before brake zone (latched to brake) | 53.30 | 51.28 | 71.14 | 71.14 | 71.14 | FAIL (367 V) |
| cue 10–25 m | 57.05 | 27.71 | 72.71 | 62.56 | 72.71 | 46.38 |
| cue 10–40 m | 30.75 | 29.43 | 29.43 | 35.48 | 29.43 | 29.43 |
| cue 10–85 m | 31.69 | all 31.69 (60–100 s slower, ~93% SoC, 1161 chatter events) | | | | |
| cue only when throttle ≤ 5 in 10–85 m | 45.40 | FAIL | 73.23 | 73.80 | 73.25 | FAIL |

- Answer given: a looped transformer is a poor fit (no multi-hop structure, deterministic known scorer, no labels, gate risk, 1 ms budget). Recommended rule + search.

### 2. User: "im looking to do ML tho"

- Proposed: fast simulator → scenario generator → teacher search → student model → hard safety shield → numpy export. Looped transformer only as a variable-compute showcase.

### 3. User (switched model to claude-fable-5-2): "any better ideas? do research online for better options"

- Web research (6 searches, 3 papers read through sub-agents). Findings:
  - TU/e papers (arXiv 2412.15379, 2603.02339): optimal lift-and-coast is a threshold switch on a "price of energy" co-state; threshold found by bisection, adapted online by PI feedback. No ML in either.
  - "Tiny Recursive Control" (arXiv 2512.16824): ~1.5M-param weight-shared block refining a control plan by simulate → error → correct. No baselines, no equal-compute comparison, no code.
  - Distilling a solver into a network drifts without DAgger; shielded RL is the standard safety pattern.
- Recommendation: learn the energy price (one number), fixed rule turns it into cues, shield on top. Looped planner optional.

### 4. User: "Yes, build it." — and chose "Yes, keep a diary" when asked about DIARY.md

**4.1 Track and data analysis** (command: inline Python over `track.csv` and the 5 CSVs)

- 15 braking zones per lap (start m: 28, 96, 132, 235, 270, 348, 425, 484, 559, 677, 698, 772, 849, 858, 925).
- `dist_to_next_brake_m ≤ 90` on 95.5% of the lap. It exceeds 90 only in three short stretches: 133–145 m, 560–587 m, 926–932 m.
- The spatial-F1 window (10–85 m before a zone, brake = 0) covers 58.2% of all rows.
- All five datasets have identical brake rows (34.1% of rows brake > 0, 31.2% brake > 1), so the driver's brake points are a fixed function of lap distance.
- Share of window rows where the driver is on throttle (> 5%): ds1 94%, ds2 70%, ds3 62%, ds4 69%, ds5 85%.
- Logged energy per lap: ds1 ~0.30 kWh (dies on lap 16), ds2/ds4 ~0.13, ds3 0.30 for laps 1–7 then 0.058, ds5 ~0.21.

**4.2 What the scorer's structure implies** (reasoning from `simulate_trace`, to be confirmed by search)

- Chatter is counted per stretch between `dist > 90` resets, so only 3 resets per lap. More than 2 cue switches per stretch are events; budget is 176 events per 22 laps. One cue pulse per braking zone (15/lap) = 24 events/lap, so the 8 chatter points are gone after ~7 laps. Up to 3 pulses per lap are free.
- Datasets whose no-cue run already ends ≥ 25% SoC (ds2, ds3, ds4) get the 25 energy points for free. There the best plan is to stay quiet: 78 pts from never cueing, more only from F1 without chatter.
- Datasets that end below 25% (ds1, ds5) need +25 SoC points for full energy marks. Time lost grows roughly with the square of coast length while energy saved grows linearly, so many short coasts beat a few long ones. Chatter points are sacrificed there.
- So the key online decision is a forecast: will this stint end ≥ 25% without help? That is where the learned model goes.

**4.3 Environment**

- Created project venv: `uv venv .venv`; installed numpy 2.5.5, pandas 3.1.1, matplotlib, numba 0.68.1.

**4.4 Fast simulator** — `solution/fastsim.py`

- Re-implements `simulate_trace` + `evaluate_scenario` on plain Python lists (reuses `test.py`'s own CSV loader). Accepts either a `step` function or a precomputed cue array.
- Check against the official numbers above: never-cue 48.22, window 10–25 m 57.05, window 10–15 m 53.30 — every per-dataset score, SoC, min voltage and chatter count identical.
- Speed: 5 scenarios × (baseline + strategy) in 0.3 s, versus ~20 s for `test.py`.
- Copied the three reference strategies to `solution/baseline_zero.py`, `baseline_window15.py`, `baseline_window25.py`.

**4.5 First coast experiments** — `solution/explore1.py`

- Found the driver's brake onsets (brake > 1 rising edges): 25–29 per lap, positions shift lap to lap. Only ~15 of them sit at the track's braking zones; the rest are mid-corner dabs at low power.
- Uniform "coast k steps (0.1 s each) before every onset" on ds1: k=1 → +6.9 % SoC for +1.5 s; k=2 → +14.0 % / +4.6 s; k=3 → +20.6 % / +8.9 s; k=4 → +26.6 % / +14.3 s. Time cost grows faster than energy, as expected.
- Step-by-step look at one 4-step coast before the 235 m zone (ds1, lap 2): saves 0.113 % SoC, costs 0.024 s. The simulator snaps speed back to the logged value at the first brake row, so a coast that ends at the brake point loses time only during the coast itself.

**4.6 Failed shortcut** — `solution/explore2.py`

- Tried to build per-onset tables (energy, time) from "all onsets coast k" runs and pick lengths with a price. Predicted Δt 0.61 s vs actual 6.39 s on ds1: adjacent onsets interact, so the attribution was wrong. Dropped.

**4.7 Compiled simulator** — `solution/simnb.py`

- numba version of the cue-array simulator: 0.18–0.20 ms per 22-lap run (vs ~30 ms pure Python), max abs difference vs the Python simulator = 0 on all five datasets with a random cue array.

**4.8 Teacher searches** (what is the best achievable score?)

- `teacher.py` — coordinate ascent over one coast length per track zone (15 numbers), objective = score. Local optima: ds1 58.94 (3 zones only, chatter-free), ds2 78.87, ds3 78.62, ds4 78.83, ds5 54.74 (all zones). Weighted 70.33.
- `explore4.py` — per-zone curves measured one zone at a time are exactly additive (predicted = actual to 2 decimals). Price sweep over all 15 zones on ds1: best 57.84 (+16.8 % SoC for +6.0 s, chatter points lost). Most efficient zones: the fast straights at 235, 425, 559, 772 m (≈0.9 % SoC per 2 steps for 0.15–0.19 s over the stint).
- `teacher_q.py` — exact search of the chatter-free structure: one pulse per chatter segment (3 per lap), all 108 zone triples × all coast lengths 0–30 from the additive tables. Best triple 235 / 772 / 132 m: weighted **71.32** (ds1 59.68, ds2–4 78.76, ds5 58.94). So three longer lifts per lap beat short lifts at every corner, because they keep the 8 chatter points.
- `teacher_q2.py` — same with the HMI rule "no cue where corner radius < 40 m". Clean straight before each zone (m): 28:22, 96:35, 132:0, 235:39, 270:11, 348:0, 425:58, 484:3, 559:36, 677:17, 698:0, 772:13, 849:33, 858:0, 925:20. Best triples 235/925/96 (70.90) and 235/849/96 (70.82). **Chosen: 96 m, 235 m, 849 m.** Ceiling with this structure ≈ 70.8 (never-cue 48.22, best static rule 57.05).

**4.9 Decision: policy structure**

- Three cue pulses per lap (zones at 96, 235, 849 m), each latched (one pulse per pass), so chatter is impossible by construction. More zones (425, 559, 28, 925, 677, 772, 270 in that order) are switched on only when the energy need is large.
- Price rule for the pulse length. In this simulator the marginal trade-off works out to: coast when time-to-brake ≤ T* = κ·m·v² / (η·price·E_1%), i.e. kinetic energy over a price of energy. Power cancels out of the formula. This is the co-state threshold of the TU/e papers.
- A learned "brain" sets the price once per lap; a deterministic guard and a voltage shield sit on top.

**4.10 Policy v0** — `solution/team_submission.py` (standalone, no imports beyond `math`), `solution/harness.py`

- 6–8 µs per step (budget 1 ms).
- Fixed-price runs (no brain, no guard), score per dataset:

| price | ds1 | ds2 | ds3 | ds4 | ds5 |
|---|---|---|---|---|---|
| 0.25 | 50.90 | 78.86 | 77.28 | 78.86 | 54.43 |
| 0.5 | 54.75 | 78.71 | 78.87 | 78.71 | 56.01 |
| 1.5 | 58.71 | 78.65 | 78.76 | 78.65 | 53.74 |
| 5.0 | FAIL (SoC 1.6 %) | 78.65 | 78.74 | 78.65 | 53.64 |

- Best fixed price per dataset gives weighted 70.63, against the 70.8 ceiling. So the price is the thing worth learning: ~1.5 for ds1, ~0.25–0.4 for ds2–4, ~0.5 for ds5.
- Bug found and fixed: at very low prices the cue started inside a corner and a radius < 40 m patch then killed the pulse (non-monotonic results). Now a cue may only start inside the clean straight before its zone (`CLEAN_M`).
- Online bookkeeping in the policy: estimate of energy saved (within ~0.3 % SoC of the truth), estimate of time lost (~10 % high), internal resistance from voltage sag (exactly 0.500 / 0.625).

**4.11 SoC guard**

- First version projected "driver keeps consuming like the worst recent lap" with no cap. On ds1 this projects −48 % and the guard went all-in: ds1 fell to 44.3. Reason: ds1's logged car runs out on lap 16, so its early rate cannot continue.
- Fix: the logged car can never use more than its own pack, so the no-cue finish has a floor. From the public data (positive logged energy up to ~5.2 kWh, simulator baseline up to 5.16 kWh) I set `B_FLOOR = −7 %`. Guard target finish SoC 2.8 % (gate is 2.0 %).
- With guard and default price 1.5: ds1 58.72, ds2 78.65, ds3 78.80, ds4 78.65, ds5 55.55 → weighted **70.44**. (An attempt to estimate the floor online from a logged/simulated energy ratio was wrong — logged `cum_energy` counts negative power, my estimate did not — so the floor is a constant.)

**4.12 Ten-zone mode check**

- With the radius rule, switching on all 10 usable zones on ds1 gives at best 54.2 (+14 % SoC, +6.5 s, chatter lost). Three zones give 58.7 at +5.5 % and ~54.7 at +9.8 %. So three zones are better up to a need of about 10 % SoC; beyond that the extra zones win.

**4.13 Scenario generator** — `solution/gen.py`

- Builds 22-lap stints lap by lap from six style pools (attack = ds1 laps 1–15, lift-coast = ds2, push = ds3 laps 1–7, recover = ds3 laps 8–22, noisy = ds4, time-optimal = ds5), with per-phase internal resistance ×1.0 or ×1.25 and a power scale.
- Check: rebuilding ds2 and ds5 lap by lap reproduces their baselines exactly (29.81 %, −2.39 %).
- Bug fixed in `fastsim.baseline`: the cache was keyed by `id(scenario)`, and Python reuses ids, so different scenarios got the same baseline. Now stored on the object. (Public-dataset results above were not affected: those objects stay alive.)
- Three kinds: single-style (25 %), composite of 2–5 phases (35 %), and "endgame" (40 %) = composite rescaled so the logged car finishes nearly empty with high resistance in the last phases, like the hidden test's description. Any plan whose logged energy exceeds 5.3 kWh is rescaled too (not physically possible otherwise).

**4.14 Hindsight labels** — `solution/labels.py` (16 processes)

- For each stint: 11 prices × {0, 3, 7} extra zones with the real policy, keep the best. 96 stints in 47 s.
- First result: single 70.7 hindsight / 70.2 guard-only; composite 67.4 / 66.3; **endgame 52.6 / 29.1 — the guard-only policy failed a gate on 47 % of endgame stints, every time the voltage gate.** Even the hindsight best sat at exactly 392 V.
- Cause: the shield predicts terminal voltage from the power the driver asks for, and I estimated that power as current × a voltage guessed from the simulator's SoC. The logged voltage can differ from that guess by 10–20 %, so power was underestimated and the shield fired too late.
- Fix: the power estimate now calibrates itself online. After every normal step the policy compares the energy the simulator actually booked (from `cum_energy_kwh`, minus the catch-up term it can compute exactly) with its own prediction, and keeps a running ratio `k_pow` over the last ~10 s. The shield also uses the instantaneous resistance and a 4 V margin (was 2 V).

**4.15 Shield hardening at lap and phase jumps**

- After the first calibration fix the voltage-gate failures on endgame stints dropped from 47 % to 6 %. The remaining failures all sat at lap or phase boundaries of generated stints, where the driver style or the internal resistance jumps and the slow running ratio `k_pow` is stale.
- Fix, three parts:
  1. Two-speed calibration: a slow ratio (`k_pow`, EMA 0.99) and a fast one (`k_fast`, EMA 0.85). The shield uses the larger of the two.
  2. A "risky" flag: during the first 25 ticks of a lap, or whenever fast and slow disagree by more than 3 %, the shield adds 10 % to its power estimate (4 % otherwise).
  3. A hard upper bound on any power estimate, `current × (588 − 0.42 × current)`, so a bad ratio can never produce a nonsense number.
- Result: **0 gate failures** in 240 fresh stints, then again 0 in 300 and in 400. (Correction added later: these runs all used seeds from 1000 upward, the same range I later used to choose `derate_hold`, so they were not truly unseen. The honest unseen-seed test is in 4.28 and it did find failures.)

**4.16 Windows multiprocessing crash (my mistake)**

- I ran a multiprocessing script by piping it to Python on standard input. On Windows the worker processes start by re-importing the main script, which is impossible for `<stdin>`, so every worker crashed and was restarted in a loop: 12.9 MB of tracebacks before I stopped the task.
- Rule from then on: every script that uses a process pool lives in a real `.py` file with an `if __name__ == "__main__":` guard.

**4.17 Second label set** — `solution/labels2.py` → `labels_train.pkl`

- 640 generated stints (seeds 20000–20639), now with the guard ON and the shield in its final form, and only the price as the label: 12 prices (0.2, 0.25, 0.3, 0.4, 0.5, 0.65, 0.8, 1.0, 1.25, 1.5, 2.0, 3.0). The extra-zone count was dropped as a label because in the first set 93 of 96 stints preferred 0 extra zones; the guard now decides escalation on its own.
- The policy logs its 18 features at the start of every lap, so each stint gives up to 22 training rows.
- Honest finding from this set: the best price in hindsight for each stint scores 61.44 on average; the best single fixed price scores 61.00. **The whole prize for predicting the price perfectly is +0.44 points.** The score is flat in the price once the guard and shield are in place.

**4.18 The brain** — `solution/train_brain.py`

- Small neural network, 18 inputs → 32 → 16 → 1 output (ReLU), predicting the logarithm of the price once per lap. Inputs: lap progress, laps left, state of charge now and in the "no cue" shadow run, energy per lap (last, mean of 3, mean, max, min), share of time at full throttle and off throttle, peak power, internal-resistance estimate, energy saved so far, time lost so far, and three naive projections of the finish.
- Target: soft label, a softmax (temperature 0.3) over the 12 prices' hindsight scores, turned into an expected log price. Median target price 0.68.
- Trained in numpy (Adam, cosine learning rate from 3e-3, 40 epochs), validation split by stint so laps of one stint never sit on both sides.
- Error in log price: train 0.213, validation 0.280; always predicting the mean gives 0.404. So the network learns something real.
- Weights are written straight into `team_submission.py` as Python lists between the `# <<BRAIN_BEGIN>>` and `# <<BRAIN_END>>` markers; the forward pass is plain Python. The submission imports only `math`, is about 32 kB, and takes 6–8 µs per call (official scorer measured 0.012 ms).
- A copy of the submission from before the weights went in is kept as `solution/team_submission_nobrain.py`.

**4.19 What the brain is worth (measured, not hoped)**

- Public sets (fast simulator): ds1 57.40, ds2 78.68, ds3 78.85, ds4 78.67, ds5 55.73 → weighted **70.25**. Never-cue is 48.22, the best static rule 57.05, the hindsight teacher ceiling about 70.8.
- 400 fresh stints: brain 61.35 (single-style 71.61, composite 64.30, endgame 54.76), 0 gate failures. Fixed price 0.5: 61.22. Fixed price 1.5: 61.02.
- So the brain adds between +0.1 and +0.45 points over a well-chosen constant. The structure (three latched pulses per lap), the SoC guard and the voltage shield carry the result. This is written down plainly so nobody presents the network as the reason for the score.

**4.20 Robustness edits to `team_submission.py`**

- `_num(d, key, default)`: every telemetry and track value goes through a reader that returns the default for a missing key, `None`, a non-number or NaN. A junk packet can no longer crash `step`.
- Playback fallback: if the first packet the policy ever sees is on a lap later than 1 (the live single-lap files start at lap 10, 21 or 22), there is no lap history for the brain's features. In that case the price is a constant: 0.4 if SoC is below 15 %, otherwise 0.7, until two laps of history exist.
- Extra keys in the returned dictionary for the driver display: `cue_reason` ("lift", "derate" or empty), `price`, `low_soc`, `volt_margin_v`, `guard_active`. The scorer only reads `lift_cue`.
- Public score unchanged after these edits: 70.25.
- Side note: a test that fed junk packets and then a lap-22 packet into the same policy object showed a price of 0.05. That is an effect of reusing one object across unrelated packets; the scorer loads a fresh module per scenario. Not chased further.

**4.21 Derate hold (anti-flicker on the voltage cue)** — `solution/compare2.py`

- Idea: once the shield fires, keep the cue on for a few ticks so it does not flicker on/off at 10 Hz.
- Hold 0 / 2 / 4 / 8 ticks: public 70.25 / 70.26 / 70.26 / 70.26; 300 fresh stints 60.71 / 60.78 / 60.80 / 60.80; zero gate failures in all four.
- Chosen default: `derate_hold = 4` (0.4 s). Small gain, steadier light for the driver.

**4.22 Partial-brake rows — decision to leave the shield condition alone**

- The simulator coasts only when cue = 1, throttle > 5 % and brake ≤ 1 %. I considered firing the shield only at brake = 0 so the display never asks for a lift while the brake is touched.
- Counted rows with 0 < brake ≤ 1 and throttle > 5: 1.2–2.3 % of all rows, with power up to 58.5 kW. Those rows can pull the voltage under the gate, so the shield must cover them. Condition stays `brake ≤ 1`.

**4.23 Live single-lap files** — `solution/hid_playback.py`

- Replayed the three files in `Data for HID opperation/` through `step`, row by row, as the live judging will.
- The files are odd inside: 626 rows cover the lap distance about three times (about 6 m per row instead of about 1.6 m).
- Tests 1 and 3: nine short lift pulses, none under braking and none in a tight corner.
- Test 2 (low SoC): ten "derate" rows, three of them with a little brake applied. In raw playback the logged voltage is not produced by my cue, so the resistance estimate means little there; the cue is still the safe side.

**4.24 User messages during the build**

- "You can spawn subagents if you want, not fable subagents tho" → subagents allowed, never on the Fable model.
- "enable remote control on this session then continue" → Remote Control switched on for this session (state "on"). The first attempt was rejected because a hook had added a field to the call; sent again exactly as the hook shaped it, accepted.

**4.25 Official scorer, final file**

- Command (from the project root):
  `.venv/Scripts/python.exe -W ignore test.py --strategy solution/team_submission.py --data-dir "Data for Algorithm" --plots-dir solution/eval_plots --json-out solution/results.json`
- The private judging file is not in the folder, so the scorer ran the five public sets.

| Scenario | Gate | Time orig → mine | End SoC orig → mine | Min V orig → mine | Chatter | Score |
|---|---|---|---|---|---|---|
| ds1_unmanaged | PASS | 1423 → 1429 s | −1.8 → 6.0 % | 387 → 416 V | 0 | 57.40 |
| ds2_lift_coast | PASS | 1422 → 1422 s | 29.8 → 30.2 % | 438 → 439 V | 0 | 78.68 |
| ds3_hard_push | PASS | 1422 → 1424 s | 28.0 → 30.9 % | 446 → 449 V | 0 | 78.85 |
| ds4_noisy_ir | PASS | 1422 → 1422 s | 29.8 → 30.0 % | 423 → 423 V | 0 | 78.67 |
| ds5_time_optimal | PASS | 1422 → 1428 s | −2.4 → 5.4 % | 315 → 401 V | 22 | 55.73 |

- **Weighted auto score 70.26 / 85** (the other 15 points are the live driver-display judging). Identical to my fast simulator, scenario by scenario.
- Note on ds1 and ds5: with no cue both fail a gate (final SoC below 2 %, voltage below 392 V) and score 0, which is why never-cue totals only 48.22; my runs finish at 6.0 % and 5.4 % with 416 V and 401 V minimum.
- Plots are in `solution/eval_plots/`, the full numbers in `solution/results.json`.

**4.26 Independent review**

- Started a review of `team_submission.py` by a separate agent on the Opus model (not Fable, as the user asked), given the code, `test.py` and the challenge text, not my conclusions. Findings and what I did about them follow below.

**4.27 Re-check of the final defaults, and a second opinion**

- `compare2.py 300 '[{}]'` with `derate_hold = 4` as the default: public 57.40 / 78.68 / 78.85 / 78.67 / 55.73 → 70.26; 300 stints: single 70.18, composite 64.21, endgame 54.90, all 60.80, zero gate failures.
- Asked the advisor (stronger reviewer model) before closing. Its points: (1) the hidden-file branch of the official scorer had never been run; (2) my "zero failures" claim used the same seeds I tuned on; (3) the brain may emit prices outside its training range; (4) wait for the independent review; (5) fill the diary gaps. All five acted on below.

**4.28 Unseen seeds: three voltage failures found, cause, fix** — `solution/final_check.py`, `solution/diag_fail.py`

- New script `final_check.py`: 2,000 generated stints from seeds 50000–51999 (never used before), records gate failures and the range of prices used.
- Result with the file as it stood: mean 61.72 (single 71.57, composite 65.80, endgame 54.77), **3 gate failures, all voltage** (seeds 50249, 50944, 51209; minimum 391.3 / 386.0 / 389.7 V). 0.15 % of stints, but each one is a zero.
- Row-by-row trace (`diag_fail.py`): all three happen in the first second of a new lap, in a high-resistance phase, with state of charge between 11 % and 28 %. At the lap seam the logged current and logged power stop matching: e.g. current falls 129.8 → 111.6 A while power rises 53.9 → 58.0 kW (415 V per amp before, 520 V after). My generator stitches laps taken from different points of the public stints, so the logged voltage jumps at every seam. The shield's power estimate was calibrated on the old lap and came out 6 kW low (56.9 vs 62.9 kW). In two cases the shield was already holding the cue on; when the hold ran out it released for one tick to "look", and that single tick dipped under 392 V.
- Whether the real hidden file has such seams is unknown (it is a composite of five named phases). A single bad tick zeroes a scenario worth 2.5 of 8 weight, so I protect against it.
- Fix in `team_submission.py`: at every lap change the fast calibration is wiped and a counter `cal_fresh` is set to 0. Until two new calibration samples have been measured on the new lap, the shield assumes the hard upper bound for power (current × full-pack voltage minus sag), i.e. the worst jump that is physically possible. New options `seam_factor` (0 = hard bound) and `seam_samples` (2). Backup of the file before this change: `solution/team_submission_pre_seam.py`.
- Variants on the same 2,000 stints:

| Variant | Public | 2,000 unseen stints | Gate failures |
|---|---|---|---|
| lap-start rule off | 70.26 | 61.74 | 2 |
| factor 1.30, 2 samples | 70.30 | 61.79 | 0 |
| hard bound, 2 samples (chosen) | 70.30 | 61.79 | 0 |
| factor 1.30, 4 samples | 70.30 | 61.78 | 0 |
| hard bound, 4 samples | 70.30 | 61.78 | 0 |

- The rule costs nothing (the first braking zone is 28 m after the line, so a cautious first few ticks lose almost no time) and the lowest voltage over all 2,000 stints rose from 386.0 V to 396.9 V. Lowest final SoC 2.83 % (gate 2.0 %).

**4.29 Price range of the brain**

- Logged the smallest and largest price used. Generated stints: 0.21 to 1.77, inside the training range 0.2–3.0. Public ds1: up to 6.34, outside it (the old clip allowed 0.05 to 20).
- Added a clamp to the training range (`price_lo = 0.2`, `price_hi = 3.0`). Effect: ds1 57.70 → 57.59, public 70.30 → 70.28, generated stints unchanged (61.79, 0 failures). Kept the clamp: 0.02 points is a cheap price for a bounded output on inputs the network has never seen. (Clamp at 2.0: 70.27.)

**4.30 Hidden-file branch of the official scorer**

- `final_check.py` also writes generated endgame stints as `BC_Hacks_hidden_judging_stress_test.csv` (with a `stint_phase` column) into `solution/_hidden_check/<seed>/` together with a copy of `track.csv` — deliberately NOT into `Data for Algorithm`, where a fake hidden file would change every later official run — and calls `test.py --hidden-only` on it.
- Three stints (before the fixes of 4.28/4.29): official and fast simulator agree to the cent: 54.43, 56.51, 56.45; baseline SoC −2.3 / −3.3 / −1.8 % → 10.2 / 14.9 / 13.9 %; lowest voltage 279 / 256 / 267 V without cue → 400 / 402 / 402 V with it. So the per-phase resistance path of the real scorer works with the submission.

**4.31 Official scorer again, after the fixes of 4.28 and 4.29** (this replaces the table in 4.25 as the current result)

| Scenario | Gate | Time orig → mine | End SoC orig → mine | Min V orig → mine | Chatter | Score |
|---|---|---|---|---|---|---|
| ds1_unmanaged | PASS | 1423 → 1428 s | −1.8 → 6.1 % | 387 → 416 V | 4 | 57.59 |
| ds2_lift_coast | PASS | 1422 → 1422 s | 29.8 → 30.2 % | 438 → 439 V | 0 | 78.68 |
| ds3_hard_push | PASS | 1422 → 1424 s | 28.0 → 30.9 % | 446 → 449 V | 0 | 78.85 |
| ds4_noisy_ir | PASS | 1422 → 1422 s | 29.8 → 30.0 % | 423 → 423 V | 0 | 78.67 |
| ds5_time_optimal | PASS | 1422 → 1428 s | −2.4 → 5.4 % | 315 → 401 V | 22 | 55.68 |

- **Weighted auto score 70.28 / 85.** `solution/results.json` and the plots in `solution/eval_plots/` were regenerated by this run.
- Hidden-file branch again on the three generated stints: official = fast simulator, 54.43 / 56.44 / 56.45, all PASS, lowest voltage 400–402 V.
- Live-lap playback again (`hid_playback.py`): tests 1 and 3 unchanged (9 pulses, no cue under braking or in tight corners). Test 2 (low SoC) now shows 12 derate rows (was 10), 3 with a little brake, because of the more careful lap-start rule; same caveat as in 4.23.

**4.32 Independent review: findings and what I did** (reviewer: separate agent on Opus; about 21 minutes, 44 tool calls; it tested against `test.py`'s own `simulate_trace`)

Nothing found in three categories: no way to crash `step` (it fuzzed every telemetry/track key with missing, None, NaN, ±inf, strings, lists, huge values, laps going backwards or jumping, no `total_laps`); the power gate cannot fail (the scorer clamps power at 75 kW); the returned dictionary cannot be misread. Findings, in its order of severity, with my action:

1. **Guard ignores the measured SoC once the −7 % floor binds** (high). If the true no-cue finish is below −7 %, the guard never reacts. It showed failures on ds1 with power scaled ×1.16 and ×1.22. My checks (`solution/scaled_ds1.py`, `solution/review_check.py`): on my own "extreme" stints (no-cue finish −13 % to −8 %, 600 stints) there was no SoC failure, but scaled ds1 failed already at ×1.08 (finish 1.57 %). The reviewer's suggested fix (drop the floor near the end; my option `floor_release_laps`) did not rescue those cases and cost 0.54 points on the public sets (ds1 57.59 → 54.64), because ds1's last laps really do use less than the recent ones. Lower floors (−9, −11) did not help either. Left off.
   - **What fixed it: a "limp home" rule that uses no projection at all.** Seen in the failing runs: the car ended at 0.86 % in every case, because the voltage shield holds everything once the pack is flat. So: when the measured gate SoC is down to `2.3 % + 0.25 % × laps still to go`, the cue stays on (released only if SoC is 0.4 % above that line again). Coasting costs 0.15 kW, so the 2 % gate cannot be lost from there. Options `limp`, `limp_soc`, `limp_per_lap`; output `cue_reason = "limp"`.
   - Result: scaled ds1 ×1.08 / 1.12 / 1.16 / 1.22 finish at 2.67 / 2.59 / 2.64 / 2.48 % (scores 47.8 / 38.5 / 36.8 / 33.7 instead of 0); scaled ds5 unchanged and fine (2.3–4.6 %). Public 70.28 unchanged, 1,000 normal stints 61.45 unchanged, 600 extreme stints 52.57 unchanged (the rule never triggers there).
2. **A jump in the logged energy counter at a stitched seam poisons the calibration** (medium-high). The scorer books `max(0, Δcum)` in one step; my calibration then pinned `k_pow` at 1.35 for ~40 s and the lap-energy history contained the jump. Fix: any step that books more than 0.003 kWh (about 108 kW) is treated as a counter jump, kept out of both calibrations and out of the lap-energy history (it still counts in the measured SoC).
   - Test `solution/stitch_test.py`, public files stitched at lap 11/12 without re-basing the counter:

| Stitch | Jump | No-cue finish | Before the review fixes | Now |
|---|---|---|---|---|
| ds2 + ds1 | +1.90 kWh | −5.5 % | FAIL SoC (0.81 %) | pass, 2.69 %, score 31.7 |
| ds1 + ds5 | 0 | −20.1 % | FAIL SoC (1.72 %) | pass, 2.57 %, score 50.7 |
| ds3 + ds5 | 0 | −3.2 % | pass, 56.1 | pass, 56.1 |
| ds5 + ds1 | +1.05 kWh | −4.9 % | FAIL SoC (1.83 %) | pass, 2.65 %, score 40.9 |
| ds4 + ds1 | +1.90 kWh | −5.6 % | pass, 48.2 | pass, 54.3 |
| ds2 + ds5 | +0.85 kWh | −3.0 % | pass, 53.6 | pass, 54.0 |

   - This matters: stitching public-style files is a plausible way to build the hidden composite, and the version before the review would have scored 0 on half of these.
3. **Shield input is not conservative under current-sensor noise** (medium). The formula equals the scorer's; but the power estimate comes from the noisy current while the scorer uses clean power. On ds4 the real voltage was up to 3.95 V under my prediction (margin is 4 V); with twice the noise 8.5 V. Added option `cur_hold` (use the largest current of the last N ticks) and clamped the current used in the upper bound at 700 A (above 1,400 A the bound went negative). Choice of `cur_hold` and margin is being measured on the vast.ai box (4.33).
4. **Lap-start rule can hold the derate until the driver lifts** (medium, points only): measured cost was nil in 4.28; ds1 chatter 0 → 4. Left as is.
5. **Latch does not guarantee ≤ 2 switches per chatter segment** (medium, points): derate pulses and escalation zones share segments with the primary pulses (ds5 22 events ≈ 1 point). Added option `derate_bridge` (keep a derate cue on while the driver is briefly off the throttle); being measured on the box.
6. Guard's saving model is optimistic at very low prices (low-medium): not changed; the limp rule now covers the shortfall.
7. **Guard used starting SoC, the gate does not** (low-medium): guard now computes in the gate's own terms, `100 − (22 / logged laps) × energy / pack`. Identical for 22-lap files starting at 100 %.
8. Shadow speed is one step late after a coasting step, so the "time lost" feature reads about 10 % low (low): only a brain input; left.
9. Live single-lap start: baseline SoC is double-counted and the guard does nothing on a single lap (low): the brain is not used for the first two laps after a mid-stint start (fixed fallback price), and the shield and limp rule do not depend on history. Left.

- Files: backup before these edits `solution/team_submission_pre_review.py`. `gen.py` got a module constant `ENDGAME_RANGE` (default unchanged, 5.05–5.30 kWh) so tests can ask for over-budget stints.
- Live-lap playback with the new rules: tests 1 and 3 as before; test 2 (lap 21, SoC 8.1 → 4.6 %): 17 pulses, 10 derate rows, limp not triggered (line is 2.8 % there).

**4.33 User: "do your training and stuff on a vast.ai box"**

- Honest note first: the present workload is small (network trains in seconds, 2,000 stints take ~1.5 minutes on this PC's 16 processes). The box is useful for much larger evaluation sets and a bigger label set.
- Account check (read-only): CLI 1.11.0, credit $37.62, one existing instance of another project (61319800, exited) — not touched.
- Asked the user before renting (it costs money): approved offer 60784337 (64-core EPYC, 113 GB, Denmark, $0.16/h).
  - Instance 63064785 created; it sat at "Preparing GPUs" for ~4.5 minutes, then "Error: GPU error, unable to start instance". Destroyed it (never ran).
- Asked again for a replacement; user: "yes, up to .30/hr, and why arent you using the gpu?"
  - Answer given: the network is tiny (18→32→16→1, ~14,000 rows) and trains in seconds on CPU; the time goes into the simulator with the policy in the loop, which is branching step-by-step code that scales across CPU cores (one stint per core). A GPU would need the simulator and policy rewritten as a batched tensor program; only worth it for a much bigger model or reinforcement learning on millions of stints.
  - Rented offer 44455688: instance **63066133**, 64-core EPYC 7702, ~32 GB RAM, Missouri, $0.182/h, label `bchacks-liftcoast`. Running after ~6 minutes (it showed "resolve host: cloud.vast.ai" while loading).
- User: "send off a subagent to figure this out while you continue experiments locally" → froze a snapshot (`bchacks_snapshot.tgz`: `test.py`, both data folders, `solution/*.py`; `team_submission.py` md5 8b10daeb…) and started a subagent (Opus, not Fable) to: set up Python on the box, reproduce the local reference numbers exactly (public 70.28; 1,000 stints 61.45; 600 extreme 52.57), then run the A/B job for `cur_hold`, `v_guard_margin` and `derate_bridge` on 6,000 normal + 3,000 extreme + 3,000 extra-noise stints, and bring the logs to `solution/vast_results/`.

**4.34 Box set-up report and first A/B job** (subagent on Opus; logs in `solution/vast_results/`)

- Box: Python 3.12.3, venv via `uv` at `/workspace/bchacks/.venv`, numpy 2.5.5, pandas 3.1.1, numba 0.68.1, matplotlib 3.11.2. `Pool(16)` → `Pool(60)` in the box copies only. The container's CPU quota is 61.4 CPUs (the host shows 128), memory limit 21.2 GiB (not the listed 32); peak use 4 GB. GPU: RTX 5070, 12 GB, driver 615.71.
- Verification: the box reproduced the local reference to the printed digit (public 70.28; 1,000 stints 61.45; 600 extreme stints 52.57). 36 s. Throughput about 70 stints/s.
- A/B job 1 (`vast_results/ab_review_options.log`), 6,000 normal + 3,000 extreme + 3,000 noisy-sensor stints (extra noise SD 4 A on the current), seeds 60000+:

| Option | Public | Normal | Extreme | Noise | Voltage failures (normal / extreme / noise) |
|---|---|---|---|---|---|
| baseline | 70.28 | 61.46 | 52.65 | 61.04 | 0 / 2 / 3 |
| `cur_hold` 3 | 70.28 | 61.43 | 52.58 | 61.00 | 0 / 2 / 4 |
| margin 6 V | 70.25 | 61.29 | 52.33 | 60.89 | 0 / 1 / 1 |
| `cur_hold` 3 + margin 6 V | 70.25 | 61.26 | 52.26 | 60.86 | 0 / 1 / 1 |
| margin 8 V | 70.17 | 61.11 | 51.96 | 60.71 | 0 / 1 / 0 |

- No SoC failures anywhere. But the larger samples found voltage failures again, and neither option removes them: a bigger margin costs 0.2–0.35 points and still leaves failures; `cur_hold` does nothing. So these are not "margin" problems.
- My mistake during this step: I uploaded new files and started job 2 while job 1 was still running its last two option sets (the `derate_bridge` rows). The harness re-reads `team_submission.py` for every stint, so those rows would have mixed two code versions. I stopped job 1 (rows above were complete before the upload and are valid) and restarted job 2 alone. A second slip: `pkill -f run_ab` matched my own remote shell and killed it; redone with the `[r]un_ab` pattern.

**4.35 Cause of the remaining voltage failures, and fixes** — `solution/diag_fail.py <suite> <seeds>`

- Reproduced locally (same seeds): extreme 62098, 62858; noise 61484, 61661, 62548.
- Cause A (extreme stints, at 6.5 m after a lap seam): the "fresh calibration" test of 4.28 counted samples. Two samples arrived at very low power (12 and 16 kW, driver barely on the throttle), which satisfied the count but carried too little energy to update the fast calibration (it needs a minimum of measured energy). The next tick was 64 kW with a 25 % jump in power per amp → 384 V. Fix: "fresh" now also requires the same minimum of measured energy that the fast calibration itself needs (`seam_den = 0.0008`), so "fresh" means "the estimate has really been updated on this lap".
- Cause B (noisy stints, mid-lap): power ramps up fast (throttle 42 → 73 % in five ticks) and the noisy current sensor reads low on the decisive tick (107 A when the true value was about 124 A). Taking the maximum of recent readings cannot help on a rising ramp. Checked whether throttle could serve as a second sensor: no, power versus throttle (or throttle × speed) scatters by ±50 %. Fix: new option `cur_ramp` — the shield adds a share of the last rise in current to the reading (a ramp that is under way continues for one more tick).
- The five failing stints: with the freshness fix alone the two extreme ones pass (lowest voltage 401 V) and the three noisy ones still fail; with `cur_ramp = 1.0` all five pass (402–404 V).
- A/B job 2 on the box measures the cost of `cur_ramp` 0 / 0.5 / 1.0, with and without margin 6 V and `derate_bridge` (`run_ab2.sh`).

**4.36 User: "use the gpu for the training round"**

- What I told the user: the gradient training of the network goes to the box's GPU (PyTorch, RTX 5070); the simulator rollouts that make labels and scores are step-by-step Python and stay on the CPU cores unless simulator and policy are rewritten as tensor code.
- New scripts for the training round (in `solution/`):
  - `train_brain_gpu.py` — PyTorch sweep on the GPU: 3 network sizes (32-16, 64-32, 64-64) × 4 label temperatures (0.15, 0.3, 0.6, 1.2) × 3 seeds = 36 networks, validation split by stint, each written as a JSON weight file.
  - `select_brain.py` — picks the network by closed-loop score on generated stints (the embedded network is the reference; a candidate with more gate failures is rejected).
  - `es_train.py` — fine-tunes the chosen network directly against the scorer with an evolution strategy (antithetic pairs, same stints for all candidates, held-out progress curve). Smoke-tested locally (2 generations).
  - `harness.fresh(..., _brain="file.json")` loads replacement weights; `train_brain.py --json` writes weights to a file instead of embedding; `review_check.py` reads its first seed from `SEED0` and prints failing seeds.
  - `round2.sh` — the whole round: option grid → 6,000-stint label set → GPU sweep → closed-loop selection → evolution strategy → final comparison on unseen stints.
- PyTorch (cu128 build, needed for the RTX 50 series) is being installed on the box.

**4.37 A/B job 2 on the box** (`solution/vast_results/ab2_shield_options.log`; same 12,000 stints as job 1; with the freshness fix of 4.35)

| Option | Public | Normal | Extreme | Noise | Voltage failures (normal / extreme / noise) |
|---|---|---|---|---|---|
| freshness fix only | 70.28 | 61.46 | 52.69 | 61.05 | 0 / 0 / 3 |
| `cur_ramp` 0.5 | 70.23 | 61.23 | 52.14 | 60.62 | 0 / 0 / 0 |
| `cur_ramp` 1.0 | 70.20 | 60.79 | 51.08 | 59.85 | 0 / 0 / 0 |
| `cur_ramp` 1.0 + margin 6 V | 70.12 | 60.57 | 50.63 | 59.57 | 0 / 0 / 0 |
| `cur_ramp` 1.0 + `derate_bridge` | 70.22 | 60.85 | 51.24 | 59.93 | 0 / 0 / 0 |

- Decisions:
  - Freshness fix: kept. Extreme failures 2 → 0, no cost (52.65 → 52.69).
  - `cur_ramp`: stays 0 for now. It removes the three noisy-sensor failures (0.1 % of stints with sensor noise about three times what ds4 has) but costs 0.23 points on every normal stint at 0.5 and 0.67 at 1.0. A certain loss of 0.2+ points is worse than a 0.1 % risk on a noise level the data does not show. Smaller settings (0.2, 0.35) are in the round-2 grid in case they are nearly free.
  - `derate_bridge`: on. Small but consistent gain (+0.06 normal, +0.16 extreme, +0.08 noise, +0.02 public), fewer cue switches.
- PyTorch on the box: first install failed with "No space left on device" (12 GB disk; uv's cache, its temp copy and the venv did not fit at once) and left a broken `torch` folder. Reinstalled with the cache on the same filesystem and hard links, cache deleted afterwards: torch 2.11.0+cu128, `cuda.is_available() = True`, RTX 5070, test matmul on the GPU ok. Disk 6.9 of 12 GB used.
- Public with the new defaults (`derate_bridge` on, freshness fix), local fast simulator: 57.59 / 78.68 / 78.85 / 78.67 / 55.77 → 70.30.
- Re-check of the stitched files and scaled stints with the current file: all six stitches pass (scores 31.7 / 50.8 / 56.2 / 40.9 / 54.3 / 54.1), scaled ds1 and ds5 all pass (final SoC 2.3–4.6 %).
- **Round 2 started on the box at 20:07 UTC** (`round2.sh`, `team_submission.py` md5 ce208ef3…): grid → small ramp test → 6,000-stint labels → GPU sweep → closed-loop selection → evolution strategy → final comparison.

**4.38 User: "make a private github repo for this and give access to these two users" (samueljyu07-eng, LY-dev1111)**

- `git init -b main` in this folder. `.gitignore`: `.venv/` (270 MB), `__pycache__/`, `*.pyc`. `.gitattributes`: `*.sh text eol=lf`, so `round2.sh` / `run_ab2.sh` keep LF line endings on checkout from Windows (CRLF would break them on the Linux box).
- Scanned the files (outside `.venv`) for API keys / tokens / passwords / private keys: none found. Largest file `solution/labels_train.pkl`, 27 MB (under GitHub's 100 MB limit).
- First commit `7e89b99`, 80 files.
- `gh` CLI is not installed, so the repo was made in the in-app browser after the user signed in to GitHub there: private repo `Idkbythispoint/BC-Hacks-CSCU-Partnership`, no README/.gitignore/license from GitHub.
- `git push -u origin main` with the stored Windows credentials: ok.
- Settings → Collaborators: invited `samueljyu07-eng` (Samuel Yu) and `LY-dev1111` (Le Yee), default write access. Both show "Pending invite" until they accept.
