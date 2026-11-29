cd /workspace/bchacks/solution
while [ ! -s wf2_pulse_r2B.out ]; do sleep 20; done
../.venv/bin/python -W ignore wf2_pulse_chain.py wf2_pulse_kadmin.py > wf2_pulse_chain.out 2>&1
../.venv/bin/python -W ignore scaled_ds1.py '[{}, {"path": "wf2_pulse_kadmin.py"}]' > wf2_pulse_scaled.out 2>&1
SEED0=440000 ../.venv/bin/python -W ignore review_check.py '[{}, {"path": "wf2_pulse_kadmin.py"}]' 1500 700 700 > wf2_pulse_review.out 2>&1
