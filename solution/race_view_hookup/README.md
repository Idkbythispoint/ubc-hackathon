# Hook-up of the strategy into the team's 3D race view

The 3D race view lives in a separate repository (`github.com/samueljyu07-eng/BCHacks2027`, local clone `D:\GPTcode\hackathon\BCHacks2027`). These files are the changes that put `solution/team_submission.py` into it as the active car. They were made in the local clone on top of commit `a152f23` and were **not pushed to that repository**.

To apply them to a fresh clone of the race view:

1. Copy `solution/team_submission.py` to `strategies/ml_lift_coast.py` in the clone.
2. Copy `hmi_filter.py` from this folder to the root of the clone.
3. In the clone: `git apply path/to/hookup.patch` (changes `cars.json`, `build_race.py`, `web/index.html`, `README.md`).
4. Rebuild the race data: `python build_race.py --harness "path/to/BC Hacks - CSCU Partnership" --data-dir "path/to/BC Hacks - CSCU Partnership/Data for Algorithm"` (15 runs, about 2 s each).
5. Serve `web/` (`python -m http.server 8001 --directory web`) and open http://localhost:8001.

What it does: adds the car `ML lift & coast` as the last (active) car, and gives it a lamp computed by `hmi_filter.py` instead of the page's plain rule, because the plain rule makes this strategy's lamp flash 467 to 689 times per stint on ds1, ds3 and ds5. Points shown by the page equal `test.py`'s: 73.65 / 80.44 / 75.49 / 80.43 / 74.40.

Pictures: `solution/demo/race3d_ml_car.png` (chase camera) and `solution/demo/race3d_ml_car_pov.png` (driver view, wheel LEDs lit).
