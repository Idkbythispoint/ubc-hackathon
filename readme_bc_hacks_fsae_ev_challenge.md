# BC Hacks — FSAE EV Energy Strategy Challenge

This repository contains the official evaluation and benchmarking harness (`test.py`) for the **BC Hacks FSAE EV Energy Management Challenge**, along with the track geometry (`track.csv`), reference telemetry datasets, single-lap Human Interface Device (HID) test traces, and a baseline template (`sample_solution.py`).

## 1. Quick Start: Running `test.py`

### Prerequisites

Ensure you have Python 3.9+ with `numpy`, `pandas`, and `matplotlib` installed:

```
pip install numpy pandas matplotlib

```

### Team Evaluation Mode (Without Private Judging Dataset)

When `BC_Hacks_hidden_judging_stress_test.csv` is not present in your working directory, `test.py` automatically detects this and evaluates your strategy across the **5 public reference datasets**:

```
python test.py --strategy my_solution.py --plots-dir ./eval_plots

```

### Official Judging Mode (With Private Stress-Test Dataset)

When `BC_Hacks_hidden_judging_stress_test.csv` is included in `--data-dir`, `test.py` automatically evaluates all **6 scenarios** (5 public + 1 private 22-lap composite stress test) and exports the full JSON report:

```
python test.py --strategy team_submission.py --plots-dir ./eval_plots --json-out results.json

```

### CLI Flags Reference

| Flag | Default | Description | 
| ----- | ----- | ----- | 
| `--strategy` | `sample_solution.py` | Path to your team's Python script containing `step(telemetry, track)`. | 
| `--data-dir` | `.` | Directory containing `track.csv` and the benchmark `.csv` files. | 
| `--plots-dir` | `eval_plots` | Output directory where comparison `.png` plots are saved. | 
| `--public-only` | `False` | Force evaluation on only the 5 public reference datasets. | 
| `--hidden-only` | `False` | Evaluate solely on the private 22-lap composite stress test. | 
| `--json-out` | `None` | Optional file path to save structured JSON benchmark results. | 

## 2. Team Submission Interface Requirements

Your submission must be a standalone Python file (e.g., `team_submission.py`) that exposes a top-level `step(telemetry, track)` function. `test.py` reloads your module fresh at the start of every scenario so module-level state resets cleanly between runs.

### Required Function Signature

```
def step(telemetry: dict, track: dict) -> dict:
    """
    Called at 10 Hz (every 0.10 s) during simulation and live HID playback.
    Must return a dictionary containing {"lift_cue": 0} or {"lift_cue": 1}.
    """
    return {"lift_cue": 0}

```

### Required Output Schema

* **`lift_cue` (`int` or `bool`):** `1` to command the driver to lift off the throttle and coast; `0` to allow normal throttle application. Any truthy integer $> 0$ is interpreted as `1`.

* **Execution Latency:** Must execute well under `100 ms` per step (10 Hz real-time budget; target `< 1.0 ms` per call).

### Input Dictionaries Passed to `step(telemetry, track)`

1. **`telemetry` (`dict`):**

   * `time_s` (`float`): Elapsed stint time in seconds.

   * `lap` (`int`): Current lap number (`1` to `22`).

   * `lap_distance_m` (`float`): Distance traveled in the current lap (`0.0` to `993.85` m).

   * `total_distance_m` (`float`): Cumulative stint distance in meters.

   * `speed_kmh` (`float`): Current vehicle speed in km/h.

   * `throttle_pct` (`float`): Driver accelerator pedal position (`0.0` to `100.0`%).

   * `brake_pct` (`float`): Driver brake pedal pressure (`0.0` to `100.0`%).

   * `bus_voltage_v` (`float`): Measured HV pack terminal voltage in Volts (hard BMS cutoff at `392.0 V`).

   * `bus_current_a` (`float`): HV DC bus current in Amperes.

   * `soc_pct` (`float`): Estimated pack State of Charge (`0.0` to `100.0`%).

   * `cum_energy_kwh` (`float`): Cumulative electrical energy consumed in kWh (`5.04 kWh` pack capacity).

   * `g_lat`, `g_long` (`float`): Lateral and longitudinal vehicle acceleration in $g$.

   * `total_laps` (`int`): Total laps in the active dataset.

2. **`track` (`dict`):**

   * `sector` (`int`): Current track sector (`1`, `2`, or `3`).

   * `grade_pct` (`float`): Track elevation gradient in percent.

   * `curvature_inv_m` (`float`): Path curvature ($1/R$) in $\text{m}^{-1}$.

   * `corner_radius_m` (`float`): Instantaneous turn radius in meters.

   * `ref_speed_kmh` (`float`): Reference cornering/straight target speed in km/h.

   * `braking_zone` (`int`): `1` if currently inside a braking zone, else `0`.

   * `dist_to_next_brake_m` (`float`): Distance in meters to the upcoming braking zone.

## 3. Automated Scoring Breakdown (85 Points + 15 HMI)

### Hard Safety Gates (Pass / Fail)

If a strategy violates any rule limit over the 22-lap normalized stint, the scenario scores **0.00**:

* **Minimum Finish SoC:** $\ge 2.0\%$ reserve at Lap 22 finish.

* **Minimum Terminal Voltage:** $\ge 392.0\text{ V}$ ($2.80\text{ V/cell}$) throughout the stint.

* **Maximum DC Bus Power:** $\le 75.0\text{ kW}$.

### Point Allocation per Scenario (85.00 Pts)

1. **Pace (45.0 pts):** Measures stint time delta ($\Delta t = t_{\text{mod}} - t_{\text{orig}}$) against the unaltered baseline run. Full `45.0` pts are awarded if $\Delta t \le +3.0\text{ s}$ across 22 laps, tapering linearly to `0.0` pts at $+33.0\text{ s}$.

2. **Energy Accuracy (25.0 pts):** Measures SoC gain over the unaltered baseline ($\text{SoC}_{\text{mod}} - \text{SoC}_{\text{orig}}$), hard-capped at $\ge 25.0\%$ improvement (or maintaining $\ge 25.0\%$ reserve when the baseline already finishes above $25\%$).

3. **Driver Ergonomics (15.0 pts):**

   * **Cue Stability / Anti-Chatter (8.0 pts):** Penalizes rapid toggling ($> 2$ transitions) within $90\text{ m}$ of braking zones, scaled per lap.

   * **Spatial Timing F1 (7.0 pts):** Rewards clean lift-and-coast cues issued inside the $10\text{ m}$ **to** $85\text{ m}$ pre-braking approach window (supporting both early coasting and late-lift strategies).

## 4. Single-Lap HID Testing & Live HMI Judging Plan (15 Points)

In addition to the offline simulation suite, four single-lap (`993.85 m`) telemetry CSV files are provided to test and judge each team's **Human Interface Device (HID)** (dashboard LEDs, audio buzzers, haptic wheel cues, or pit-wall telemetry displays).

### Single-Lap HID Datasets

| File | Scenario | Purpose | 
| ----- | ----- | ----- | 
| `hid_test_1_nominal_push.csv` | **Public Test 1:** Lap 1, 78% SoC | Verifies clean lift cues on high-speed straights (`> 90 km/h`) with zero false triggers mid-corner. | 
| `hid_test_2_low_soc_sag.csv` | **Public Test 2:** Lap 21, 8.2% $\rightarrow$ 2.0% SoC | Verifies urgent energy-conservation cues and low-voltage warnings as terminal voltage approaches `393 V` (`392 V` cutoff). | 
| `hid_test_3_noisy_chatter.csv` | **Public Test 3:** Lap 10, 52% SoC, noisy bus sensors | Verifies signal filtering/hysteresis so voltage/current spikes do not cause rapid LED/audio flicker. | 
| `hid_judging_single_lap.csv` | **Private Judging Lap:** Lap 22, 6.5% $\rightarrow$ 2.02% SoC | Official 46-second live judging playback combining noisy internal resistance, low-SoC sag (`392.8 V`), and tight reserve margin. | 

### Step-by-Step Judging Execution Plan (5 Minutes per Team)

1. **Setup & Connection (60 s):**

   * Team connects their HID hardware (serial/USB, CAN-bridge, Wi-Fi WebSocket, or local screen) to their laptop running their submission script.

   * Judges confirm the team is running the exact same `step(telemetry, track)` logic submitted for `test.py`.

2. **Pre-Flight Sanity Check (30 s):**

   * Team streams `hid_test_1_nominal_push.csv` at `1x` real-time speed (`45.8 s`) to verify hardware communication, power, and cue visibility before official scoring begins.

3. **Official Live Judging Playback (`hid_judging_single_lap.csv`, 60 s):**

   * Judges feed `hid_judging_single_lap.csv` row-by-row (`46.2 s` single lap) into the team's `step(telemetry, track)` pipeline driving their physical HID.

   * **What Judges Observe Live:**

     * **Braking-Zone Approach (`10–85 m` before corners):** Does the HID clearly and unmistakably signal `lift_cue == 1` early enough for a driver wearing a helmet to react?

     * **Cornering & Braking Suppression:** Does the HID immediately clear the lift cue once `brake_pct > 0` or inside tight corners (`corner_radius_m < 40 m`)?

     * **Zero Chatter Under Sensor Noise:** During high-current sag spikes (`392.8 V`–`394.5 V`), does the indicator hold steady rather than strobing/buzzing erratically?

     * **End-of-Stint Awareness:** Does the interface communicate critical low-SoC (`< 5%`) / voltage-floor proximity without distracting the driver?

4. **HMI Rubric Scoring (15.0 Pts Total):**

   * **Clarity & Peripheral Legibility (5.0 pts):** Immediate driver comprehension of Lift vs. Push states at a glance.

   * **Cue Stability & Ergonomics (5.0 pts):** Absence of distracting flicker/chatter during noisy telemetry and smooth transitions into braking zones.

   * **System Integration & Real-Time Responsiveness (5.0 pts):** Clean live ingestion of `telemetry` + `track` packets with zero dropped frames or lag during the 46-second judging lap.