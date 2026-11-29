cd /workspace/bchacks/solution
V='{"ship": {}, "kad": {"path": "wf2_pulse_kadmin.py"}}'
../.venv/bin/python -W ignore wf2_vpulse_regret.py 445000 1500 A "$V" > wf2_vpulse_A.out 2>&1
../.venv/bin/python -W ignore wf2_vpulse_regret.py 446500 1500 B "$V" > wf2_vpulse_B.out 2>&1
cd /workspace/bchacks && .venv/bin/python -W ignore test.py --strategy solution/wf2_pulse_kadmin.py --data-dir "Data for Algorithm" --plots-dir /tmp/wf2_vpulse_plots --json-out /tmp/wf2_vpulse.json > solution/wf2_vpulse_official.out 2>&1
cd /workspace/bchacks/solution
SEED0=447000 ../.venv/bin/python -W ignore review_check.py '[{}, {"path": "wf2_pulse_kadmin.py"}]' 1000 500 500 > wf2_vpulse_review.out 2>&1
echo DONE > wf2_vpulse_done.flag
