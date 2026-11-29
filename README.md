# BC Hacks '26: FSAE EV lift-and-coast strategy

Track: UBCO Motorsports. We built the software that tells a driver when to lift off the throttle so a 22-lap endurance run finishes with battery and voltage to spare, at almost no cost in lap time.

**The submission is one file: `solution/team_submission.py`.**
It exposes `step(telemetry, track) -> {"lift_cue": 0 | 1}`, imports only `math`, and is called once per 0.1 s row.

## Run it

```
pip install -r requirements.txt
python test.py --strategy solution/team_submission.py --data-dir "Data for Algorithm" --plots-dir solution/eval_plots --json-out solution/results.json
```

Result on the five public stints (official `test.py`): **76.92 / 85**, all safety gates pass.

| Stint | Score |
|---|---|
| ds1 unmanaged | 73.65 |
| ds2 lift and coast | 80.44 |
| ds3 hard push | 75.49 |
| ds4 noisy, high resistance | 80.43 |
| ds5 time optimal | 74.40 |

A run with no cues scores 48.22 on the same stints. ds1 and ds5 fail the 2 % SoC and 392 V gates without cues.

## The trained networks

Each hand-built model has a neural version: a small network trained in PyTorch that makes the final per-row lift decision, and runs in NumPy at race time. The hand-built code still computes its inputs (price, lap memory, driver delays) and keeps the block rules and the voltage and charge safety shield.

| Network | File | Plans for | Training | Official score |
|---|---|---|---|---|
| Model 1 neural | `solution/nn_perfect.py` | perfect driver | behaviour cloning, then evolution strategies | 76.97 |
| Model 2 neural | `solution/nn_m2.py` | late driver who misses cues | behaviour cloning + DAgger | 75.81 |
| Model 3 neural | `solution/nn_m3.py` | perfect driver, followable light | behaviour cloning + DAgger, then evolution strategies | 75.61 |
| Model 4 neural | `solution/nn_m4.py` | late driver, followable light | behaviour cloning + DAgger | 75.36 |

Run one with `python test.py --strategy solution/nn_perfect.py --data-dir "Data for Algorithm"`. Training scripts: `nn_core.py`, `nn_bc_train.py`, `es_train.py`, `nn_export.py` (`pip install -r requirements-train.txt`).

Model 1 neural trained partly on rows from the public stints, so its 76.97 is in-sample. On 100 held-out generated stints it beat the hand-built Model 1 by 0.105 points (plus or minus 0.022) with the perfect driver, but scored 2.38 lower (plus or minus 0.61) with our simulated typical driver. We found the gain after the submission was frozen, so the hand-built file stayed as the entry.

## How it works

Every row, the policy asks: is a lift here worth it?

`value = energy saved (% SoC) + lift-window credit - price x seconds lost`

- **Price:** the exchange rate between battery and lap time. A small neural network sets it on lap 1. After that a per-lap controller adjusts it from what the last laps actually saved and cost.
- **Brake memory:** brake points from earlier laps tell it how soon the next braking zone is, because time lost before that point is forgiven.
- **Two modes:** if the stint would finish above 25 % SoC anyway, it gives one clean pulse per braking approach. If it would finish below 25 %, every saved percent scores, so it decides each row on its own value.
- **Safety:** a forced lift when pack voltage is predicted to come within 4 V of the 392 V cutoff, a guard that protects the 2 % SoC gate, and a last-resort "limp home" cue.

## Other models (extras, not the submission)

All in `solution/`. They need `cand_v10.py` and `human_aware.py` next to them, so do not move files out of this folder.

| Model | Files | Driver assumed | Cue rules | Official score |
|---|---|---|---|---|
| 1 (submission) | `team_submission.py` | Perfect | None | 76.92 |
| 2 | `model2_human.py` | Imperfect (late, misses cues) | Loose | 75.60 |
| 3 | `driver_mode_v2.py` | Perfect | Anti-flicker: at most 12 blocks per lap, each block and gap at least 6 rows | 75.34 |
| 4 | `model4_human.py` | Imperfect | Anti-flicker | 75.13 |

Neural versions are `nn_perfect.py`, `nn_m2.py`, `nn_m3.py` and `nn_m4.py` (see the table above). Files named `*_pedal*` use an extra `driver_lift` input that the official data does not have. Official scoring never uses it.

Models 2 and 4 learn the driver's reaction delay from the energy counter, start blocks early by that delay, and make up energy after missed cues.

In our own human-driver test (generated stints, typical driver), mean scores were: model 1 45.8, model 3 56.3, model 4 63.0, model 2 64.1. The official scorer assumes a perfect, instant driver, so it favours model 1.

## Driver display and demo

- `solution/hmi/`: driver display (lamp logic that never lights during braking or tight corners, steady warnings, lap strip). See `solution/hmi/README.md`.
- `web/presentation.html`: presentation page. Run `python -m http.server 8000` inside `web/` and open `http://localhost:8000/presentation.html`.
- `web/index.html`: 3D race viewer. It can drive the ESP32 wheel over Web Serial.
- `hardware/`: ESP32 steering-wheel firmware, tested on a board and shown live.
- Live driver display for the judges' lap file: `python solution/hmi/hmi_server.py`, then open http://localhost:8765 (see `solution/hmi/README.md`).
- `solution/demo/race_demo_ds1.mp4`: demo video of the ds1 stint.

## Theme: Afterlife

Coasting spends momentum the car already has instead of new battery. Protecting the pack from running flat keeps it healthy for later use. Recorded telemetry from past stints is reused to tune the strategy.

## Honest limits

- `test.py` is a simplified proxy of the car. Scores here are a guide, not the real car.
- The hidden judging stint is not in this repo. `solution/_hidden_check/` holds stand-ins we generated ourselves, not the organisers' file. On the public stints we score 1.60 times the no-cue run (76.92 against 48.22); on the hidden stint the ratio depends on whether the no-cue run fails its gates, which we cannot check.
- On low-battery stints the cue switches 80 to 95 times a lap, which gives up the 8 chatter points on purpose. A driver could not follow it, which is why model 3 exists.
- `first_row_cue` in `team_submission.py` is scorer bookkeeping (it avoids `test.py` booking the log's starting energy counter on row 0), not driving strategy.
- Mean step time is under 1 ms. A few single steps in the Model 3 and Model 4 files and their neural versions take over 100 ms (151 to 156 ms). The Model 2 files peak at 40 to 43 ms. The submission peaks around 4 ms.
- With a typical late driver, no human-aware model reaches zero voltage-gate failures on all generated stints.
- Evolution strategies on top of behaviour cloning gave a perfect-driver gain for Models 1 and 3 (+0.105 and +0.44 on 100 generated stints) and no validated gain for Models 2 and 4. With our simulated typical driver the tuned Models 1 and 3 score below their hand-built versions (-2.38 and -0.97).
- Models 3 and 4 still go over the chatter budget on ds1 and ds5 (about 365 events against 176), so the block limit does not win the chatter points back there.

## Provided materials and credits

- Provided by the challenge, not our work: `test.py`, `Data for Algorithm/`, `Data for HID opperation/`, the challenge brief `.docx` and `readme_bc_hacks_fsae_ev_challenge.md`.
- Third-party libraries, fonts, textures and models used by the web app, with sources and licences: `web/ASSETS.md`. The EV1 car model (`web/assets/ev1.glb`) was made by our team.

## How we built it

We used AI coding assistants (Claude Code and its sub-agents), which the event rules allow, to write and run much of the code, the training and evaluation scripts and the presentation page. The team set the direction, chose between approaches, checked the official scores and built and tested the ESP32 wheel. `DIARY.md` logs each step.

The 3D race viewer, the EV1 car model and the ESP32 firmware were built by our team during the hackathon in a separate repo (https://github.com/samueljyu07-eng/BCHacks2027) and copied into `web/` and `hardware/`.

## Repo layout

- `solution/`: the strategy files above, test scripts, results. `solution/README.md` is a map.
- `hardware/`: ESP32 firmware.
- `requirements.txt`, `requirements-train.txt`: Python dependencies.
- `QA.md`, `MODELS_PITCH.md`, `DEVPOST.md`: judging prep and the submitted Devpost text.
- `solution/runs_local/`: logs and result dumps from experiments.
- `web/`: presentation page and 3D viewer.
- `DIARY.md`: step-by-step work log.
