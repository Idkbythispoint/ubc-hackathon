cd /workspace/bchacks/solution
V='{"ship_rf": {"row_force": true}, "kadmin_rf": {"path": "wf2_pulse_kadmin.py", "row_force": true}}'
../.venv/bin/python -W ignore wf2_pulse_regret.py wf2_pulse_scan_440000_5000.json 441000 441700 10 "$V" > wf2_pulse_r4_rowforce.out 2>&1
../.venv/bin/python -W ignore wf2_pulse_tail.py ds2,ds4 '{}' wf2_pulse_kadmin.py > wf2_pulse_tail_pub_kad.out 2>&1
