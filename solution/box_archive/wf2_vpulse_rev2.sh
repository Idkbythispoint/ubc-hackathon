cd /workspace/bchacks/solution
SEED0=448500 ../.venv/bin/python -W ignore review_check.py '[{}, {"path": "wf2_pulse_kadmin.py"}]' 1000 500 500 > wf2_vpulse_review2.out 2>&1
echo DONE > wf2_vpulse_done2.flag
