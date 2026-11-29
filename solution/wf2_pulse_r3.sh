cd /workspace/bchacks/solution
V='{"var_kad": {"path": "wf2_pulse_variant.py", "wp_kad": 1}, "kadmin": {"path": "wf2_pulse_kadmin.py"}}'
../.venv/bin/python -W ignore wf2_pulse_regret.py wf2_pulse_scan_440000_5000.json 440000 441000 10 "$V" > wf2_pulse_r3_ident.out 2>&1
