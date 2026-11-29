# BC Hacks '26: FSAE EV lift-and-coast strategy

Track: UBCO Motorsports. We built the software that tells a driver when to lift off the throttle so a 22-lap endurance run finishes with battery and voltage to spare, at almost no cost in lap time.

**The submission is one file: `solution/team_submission.py`.**
It exposes `step(telemetry, track) -> {"lift_cue": 0 | 1}`, imports only `math`, and is called once per 0.1 s row.

## Run it

```
pip install numpy pandas matplotlib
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

Neural versions are `nn_perfect.py` and `nn_m2.py`, `nn_m3.py`, `nn_m4.py` (behaviour cloning of the structured models). Files named `*_pedal*` use an extra `driver_lift` input that the official data does not have. Official scoring never uses it.

Models 2 and 4 learn the driver's reaction delay from the energy counter, start blocks early by that delay, and make up energy after missed cues.

In our own human-driver test (generated stints, typical driver), mean scores were: model 1 45.8, model 3 56.3, model 4 63.0, model 2 64.1. The official scorer assumes a perfect, instant driver, so it favours model 1.

## Driver display and demo

- `solution/hmi/`: driver display (lamp logic that never lights during braking or tight corners, steady warnings, lap strip). See `solution/hmi/README.md`.
- `web/presentation.html`: presentation page. Run `python -m http.server 8000` inside `web/` and open `http://localhost:8000/presentation.html`.
- `web/index.html`: 3D race viewer.
- `solution/demo/race_demo_ds1.mp4`: demo video of the ds1 stint.

## Theme: Afterlife

Coasting spends momentum the car already has instead of new battery. Protecting the pack from running flat keeps it healthy for later use. Recorded telemetry from past stints is reused to tune the strategy.

## Honest limits

- `test.py` is a simplified proxy of the car. Scores here are a guide, not the real car.
- The hidden judging stint is not in this repo. Our 2x-over-no-cue estimate holds only if the no-cue run fails the hidden stint's gates, which we believe likely but cannot check.
- On low-battery stints the cue switches 80 to 95 times a lap, which gives up the 8 chatter points on purpose. A driver could not follow it, which is why model 3 exists.
- `first_row_cue` in `team_submission.py` is scorer bookkeeping (it avoids `test.py` booking the log's starting energy counter on row 0), not driving strategy.
- Mean step time is under 1 ms. A few single steps in the Model 3 and Model 4 files and their neural versions take over 100 ms (151 to 156 ms). The Model 2 files peak at 40 to 43 ms. The submission peaks around 4 ms.
- With a typical late driver, no human-aware model reaches zero voltage-gate failures on all generated stints.
- Reinforcement learning on top of the neural models gave a small gain for model 1 (about +0.125 on unseen stints) and no validated gain for models 2 to 4.

## Repo layout

- `solution/`: the strategy files above, test scripts, results.
- `solution/runs_local/`: logs and result dumps from experiments.
- `web/`: presentation page and 3D viewer.
- `DIARY.md`: step-by-step work log.
