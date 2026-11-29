# Driver display (stand-alone)

A full-screen cockpit screen for the lift cue, fed live from `solution/team_submission.py` (used as it is). Python standard library only.

```powershell
python solution/hmi/hmi_server.py
```

Then open http://localhost:8765, pick a lap and press **Start** (or Space). To play the judges' file, pass its path: `python solution/hmi/hmi_server.py path\to\hid_judging_single_lap.csv`.

Keys: Space start, X stop, 1 to 9 start that file, T lamp test, S sound, F full screen.

## What it shows
- **LIFT**: the whole panel and the light bar turn amber, with a short tone. **PUSH**: dark panel.
- The lamp goes dark on the same frame the brake is touched or the corner radius drops under 40 m.
- It lights only on a real instruction from the strategy (not on its "hold" frames or the first-row cue), never twice within 0.5 s, not mid-braking, and not just before a tight corner or braking zone.
- Light bar count-in: fills from the edges when a place where the lamp came on last time round is 1.5 / 1.0 / 0.5 s away.
- Low charge (under 5 %) and voltage near the 392 V cut-off are separate, steady bands. They never flash.
- Bottom line for judges: the raw strategy cue beside what the lamp does with it, per-frame lateness, missed frames.

## Checks
```powershell
python solution/hmi/check_lamp.py
```
Replays the three HID laps without a screen and fails if the lamp is ever lit while braking or in a tight corner. Measured: 6 to 7 flashes per file, 0.3 to 0.5 s each, none while braking or in a tight corner. Live run of `hid_test_2`: 626 of 626 frames, latest 1.1 ms, none missed.

`make_standin.py` builds three guesses at the private judging lap (lap 22, 6.5 % to 2.02 %, noisy) in `standins/`; `full_stint_lamp.py` measures the lamp over the five full stints.

## Not finished
- No circuit map (only the straight lap strip).
- Still pictures for this README were not captured.
- The team's 3D race view (`BCHacks2027`) now carries the same lamp rules (`hmi_filter.py` there), so this screen is a fallback, not the main display.
