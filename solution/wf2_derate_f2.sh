cd /workspace/bchacks/solution
for dm in 0 2; do
echo "== wf2_dmode $dm"
../.venv/bin/python -W ignore wf2_derate_fcacc.py 150 461600 endgame '{"wf2_dmode":'$dm'}'
done
