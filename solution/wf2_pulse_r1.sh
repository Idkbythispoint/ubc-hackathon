cd /workspace/bchacks/solution
P=wf2_pulse_variant.py
V='{"ship": {}, "var0": {"path": "'$P'"}, "kad": {"path": "'$P'", "wp_kad": 1}, "kadbr": {"path": "'$P'", "wp_kad": 1, "wp_bridge": 1}, "kadbr_p": {"path": "'$P'", "wp_kad": 1, "wp_bridge": 1, "wp_bridge_pen": 0.0005}, "endnw2": {"path": "'$P'", "wp_end_nw": 2}}'
../.venv/bin/python -W ignore wf2_pulse_regret.py wf2_pulse_scan_440000_5000.json 440000 442500 10 "$V" > wf2_pulse_r1A.out 2>&1
