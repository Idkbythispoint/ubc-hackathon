#!/bin/bash
# wf2_vrow queue: all jobs sequential, one Pool(24) job at a time.
cd /workspace/bchacks/solution
PY="/workspace/bchacks/.venv/bin/python -W ignore"
V5='{"base":{}, "cand":{"path":"wf_row_candidate_m2.py"}, "m2_p20":{"path":"wf_row_candidate_m2.py","row_pmin":2.0}, "m2_p24":{"path":"wf_row_candidate_m2.py","row_pmin":2.4}, "m2_p25":{"path":"wf_row_candidate_m2.py","row_pmin":2.5}}'
V4='{"base":{}, "cand":{"path":"wf_row_candidate_m2.py"}, "m2_p20":{"path":"wf_row_candidate_m2.py","row_pmin":2.0}, "m2_p24":{"path":"wf_row_candidate_m2.py","row_pmin":2.4}}'
echo "start $(date)" > wf2_vrow_queue.log
$PY wf2_vrow_regret.py 1500 410000 mix "$V5" wf2_vrow_mixA.json > wf2_vrow_mixA.out 2>&1; echo "mixA done $(date)" >> wf2_vrow_queue.log
$PY wf2_vrow_regret.py 1500 412000 mix "$V5" wf2_vrow_mixB.json > wf2_vrow_mixB.out 2>&1; echo "mixB done $(date)" >> wf2_vrow_queue.log
SEED0=416000 $PY review_check.py '[{}, {"path":"wf_row_candidate_m2.py"}]' 1500 700 700 > wf2_vrow_gate.out 2>&1; echo "gate done $(date)" >> wf2_vrow_queue.log
$PY wf2_vrow_regret.py 600 414000 endgame "$V4" wf2_vrow_endgame.json > wf2_vrow_endgame.out 2>&1; echo "endgame done $(date)" >> wf2_vrow_queue.log
$PY wf2_vrow_regret.py 600 415000 composite "$V4" wf2_vrow_composite.json > wf2_vrow_composite.out 2>&1; echo "composite done $(date)" >> wf2_vrow_queue.log
echo "ALL DONE $(date)" >> wf2_vrow_queue.log
