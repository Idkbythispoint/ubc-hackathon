#!/bin/bash
cd /workspace/bchacks/solution
PY="../.venv/bin/python -W ignore"
( WF_PATH=cand_v7.py $PY wf_crash_data.py > v7_crash_data.out 2>&1 ) &
( $PY v7_hidpolicy.py > v7_hidpolicy.out 2>&1 ) &
$PY v7_feasoff.py 455000 500 > v7_feasoff_455000.out 2>&1
wait
V7_OURS=cand_v7_nof.py $PY v7_feasoff.py 456000 500 > v7_feasoff_456000_nof.out 2>&1
V7_PATH=/workspace/bchacks/solution/cand_v7.py $PY v7_feasoff_noisy.py 454000 500 4.0 off > v7_feasoff_noisy_off_v7.out 2>&1
V7_PATH=/workspace/bchacks/solution/cand_v7_nof.py $PY v7_feasoff_noisy.py 454000 500 4.0 off > v7_feasoff_noisy_off_nof.out 2>&1
V7_PATH=/workspace/bchacks/solution/cand_v7.py $PY v7_feasoff_noisy.py 454000 500 4.0 nooff > v7_feasoff_noisy_nooff_v7.out 2>&1
echo done > v7_side.flag
