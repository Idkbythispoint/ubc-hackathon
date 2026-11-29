#!/bin/bash
cd /workspace/bchacks/solution
PY="../.venv/bin/python -W ignore"
V="{\"base\": {}, \"full\": {\"path\": \"cand_v7.py\"}, \"noK\": {\"path\": \"cand_v7.py\", \"pl_kadane\": false}, \"noF\": {\"path\": \"cand_v7.py\", \"first_row_cue\": false}, \"noR\": {\"path\": \"cand_v7.py\", \"row_loss\": 0, \"row_pmin\": 2.5}}"
$PY regret2.py 3000 500000 "$V" > v7_abl_500000.out 2>&1
$PY regret2.py 3000 510000 "$V" > v7_abl_510000.out 2>&1
echo done > v7_abl.flag
