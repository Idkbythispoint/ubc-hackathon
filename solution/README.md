# Map of solution/

The folder is flat because the model files import each other by name. Do not move files.

1. **Submission:** `team_submission.py` (hand-built Model 1, imports only `math`).
2. **Other hand-built models:** `model2_human.py` (Model 2), `driver_mode_v2.py` (Model 3), `model4_human.py` (Model 4). They need `cand_v10.py` and `human_aware.py`. Files named `*_pedal*` read an extra `driver_lift` input that the official data does not have.
3. **Trained networks:** `nn_perfect.py`, `nn_m2.py`, `nn_m3.py`, `nn_m4.py` (plus `*_bc.py` behaviour-cloning-only versions and `*_es_attempt.py` unvalidated end points).
4. **Training pipeline:** `nn_core.py`, `nn_bc_train.py`, `es_train.py`, `nn_export.py`.
5. **Simulated human driver and evaluation:** `human_sim.py`, `final_check.py`; final numbers in `runs_local/final/` (`results.json`, `results_table.txt`, `official_*.txt`).
6. **Driver display:** `hmi/` (see `hmi/README.md`).
7. **Presentation data:** `pres_fill.py`, `pres_timeline.py`, `cars_presentation.json`.
8. **Everything else** (`runs_local/`, `box_archive/`, logs) is experiment history kept for the record. `box_archive/` is a raw copy of the rented-server workspace and mostly duplicates this folder.
9. `_hidden_check/`: our own generated stand-ins, not the organisers' hidden file (see its README).
