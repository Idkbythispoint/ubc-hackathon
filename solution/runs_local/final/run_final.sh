#!/bin/bash
# final common evaluation (human-in-the-loop harness, NOT the official score)
cd /workspace/final/solution
P=/venv/main/bin/python
S="$(cat runs_local/strats.json)"
$P -W ignore ha_eval.py pub "$S" perfect,good,typical,tired 10 runs_local/final_pub.json 16 > runs_local/final_pub.out 2>&1 &
$P -W ignore ha_eval.py gen "$S" typical,perfect,good,tired 3 runs_local/final_gen.json 64 --n=100 --seed0=7300000 > runs_local/final_gen.out 2>&1 &
wait
echo ALLDONE > runs_local/final_done.flag
