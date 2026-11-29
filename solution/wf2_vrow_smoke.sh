cd /workspace/bchacks/solution
PY="../.venv/bin/python -W ignore"
$PY regret2.py 100 419800 '{"base":{}}' > wf2_vrow_smoke_r2.out 2>&1
$PY wf2_vrow_regret.py 100 419800 mix '{"base":{}, "cand":{"path":"wf_row_candidate_m2.py"}}' wf2_vrow_smoke.json > wf2_vrow_smoke.out 2>&1
