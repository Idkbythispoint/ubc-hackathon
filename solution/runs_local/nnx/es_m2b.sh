cd /workspace/nnx/solution
pkill -f "^/venv/main/bin/python -W ignore nnx_es.py m3"
sleep 3
mkdir -p runs_local/nnx/es_m2b
nohup /venv/main/bin/python -W ignore nnx_es.py m2 runs_local/nnx/dag2b_m2.json runs_local/nnx/es_m2b --workers 21 --pairs 8 --stints 9 --val_n 40 --val_every 4 --hours 1.4 --patience 10 --sigma 0.02 --lr 0.003 --l2 0.5 --seed0 7070000 > runs_local/nnx/es_m2b.out 2>&1 &
