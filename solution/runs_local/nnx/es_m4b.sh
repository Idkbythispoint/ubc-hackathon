cd /workspace/nnx/solution
mkdir -p runs_local/nnx/es_m4b
nohup /venv/main/bin/python -W ignore nnx_es.py m4 runs_local/nnx/dag2_m4.json runs_local/nnx/es_m4b --workers 22 --pairs 8 --stints 9 --val_n 40 --val_every 4 --hours 1.85 --patience 10 --sigma 0.02 --lr 0.003 --l2 0.5 --seed0 7065000 > runs_local/nnx/es_m4b.out 2>&1 &
