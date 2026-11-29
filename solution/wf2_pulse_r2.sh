cd /workspace/bchacks/solution
P=wf2_pulse_variant.py
V='{"ship": {}, "kad": {"path": "'$P'", "wp_kad": 1}, "kad_e0": {"path": "'$P'", "wp_kad": 1, "wp_kad_e": 0}, "kadbr_p": {"path": "'$P'", "wp_kad": 1, "wp_bridge": 1, "wp_bridge_pen": 0.0005}, "kad_fpw2.7": {"path": "'$P'", "wp_kad": 1, "wp_fpw": 2.7}}'
../.venv/bin/python -W ignore wf2_pulse_regret.py wf2_pulse_scan_440000_5000.json 442500 445000 10 "$V" > wf2_pulse_r2B.out 2>&1
