#!/bin/bash
# final evaluation of the four structured human-model files (human-in-the-loop harness, NOT official)
cd /workspace/st/solution
P=/venv/main/bin/python
$P -W ignore ha_eval.py gen "$(cat runs_local/st_final_gen.strats.json)" typical 3 runs_local/st_final_gen_typ.json 40 --n=100 --seed0=7200000 > runs_local/st_final_gen_typ.out 2>&1
$P -W ignore ha_eval.py gen "$(cat runs_local/st_final_gen2.strats.json)" good,tired 1 runs_local/st_final_gen_gt.json 40 --n=100 --seed0=7200000 > runs_local/st_final_gen_gt.out 2>&1
$P -W ignore ha_eval.py pub "$(cat runs_local/st_final_pub.strats.json)" perfect,good,typical,tired 10 runs_local/st_final_pub.json 40 > runs_local/st_final_pub.out 2>&1
echo ALLDONE >> runs_local/st_final_pub.out
