#!/bin/bash
# Round 2 on the vast.ai box. Run from /workspace/bchacks/solution :
#   nohup bash round2.sh > round2.out 2>&1 &
# Steps: option grid (CPU) -> bigger label set (CPU rollouts) -> network sweep trained on the GPU
#        -> closed-loop selection (CPU rollouts) -> evolution-strategy fine-tune (CPU rollouts)
#        -> final comparison on stints none of the steps has seen.
PY=../.venv/bin/python
NP=${NP:-60}
echo "== GPU training sweep $(date)"
nvidia-smi --query-gpu=name,memory.used,utilization.gpu --format=csv > r2_gpu.log 2>&1
$PY -W ignore train_brain_gpu.py labels_big.pkl --out brains --epochs 30 > r2_train_gpu.log 2>&1
echo "== closed-loop selection $(date)"
# three best models per label temperature by validation error go to the closed-loop test
CANDS=$($PY -c "
import json, glob, collections
d = collections.defaultdict(list)
for f in glob.glob('brains/*.json'):
    j = json.load(open(f)); d[j['tau']].append((j['val_rmse'], f))
print(' '.join(f for t in sorted(d) for _, f in sorted(d[t])[:3]))")
$PY -W ignore select_brain.py 400000 2000 $NP sup_best.json $CANDS > r2_select.log 2>&1
echo "== evolution strategy $(date)"
START=""; [ -f sup_best.json ] && START="sup_best.json"
$PY -W ignore es_train.py 40 30 60 $NP 0.03 0.02 $START > r2_es.log 2>&1
echo "== final comparison $(date)"
CFG='[{},{"_brain":"es_brain_best.json"},{"use_brain":false,"price":0.5},{"use_brain":false,"price":0.65}]'
[ -f sup_best.json ] && CFG='[{},{"_brain":"sup_best.json"},{"_brain":"es_brain_best.json"},{"use_brain":false,"price":0.5},{"use_brain":false,"price":0.65}]'
$PY -W ignore review_check.py "$CFG" 6000 3000 0 > r2_final.log 2>&1
echo "ROUND2B_DONE $(date)"
