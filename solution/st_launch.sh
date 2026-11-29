#!/bin/sh
# st_launch.sh <tag> <mode> <strats json file (local)> <levels> <nseeds> <workers> [flags...]
# runs ha_eval.py on the box in /workspace/st/solution, detached; output runs_local/<tag>.json/.out
cd "/d/GPTcode/hackathon/BC Hacks - CSCU Partnership/solution"
tag=$1; mode=$2; sj=$3; lv=$4; ns=$5; nw=$6; shift 6
scp -q -o StrictHostKeyChecking=no -P 32110 "$sj" root@ssh6.vast.ai:/workspace/st/solution/runs_local/$tag.strats.json 2>/dev/null
ssh -o StrictHostKeyChecking=no -p 32110 root@ssh6.vast.ai "cd /workspace/st/solution && setsid nohup /venv/main/bin/python -W ignore ha_eval.py $mode \"\$(cat runs_local/$tag.strats.json)\" $lv $ns runs_local/$tag.json $nw $* < /dev/null > runs_local/$tag.out 2>&1 &" 2>/dev/null
echo launched $tag
