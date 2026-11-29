cd /workspace/bchacks/solution
P=../.venv/bin/python
while [ ! -f wf2_vmode_run1.done ]; do sleep 20; done
$P -W ignore wf2_vmode_stress.py > wf2_vmode_stress.out 2>&1
SEED0=426000 $P -W ignore review_check.py '[{}, {"path":"wf_mode_variant.py","wf_fast_x":15}]' 1000 500 500 > wf2_vmode_review.out 2>&1
$P -W ignore pubtest.py '[{"path":"wf_row_candidate_m2.py"}, {"path":"wf2_vmode_m2.py"}, {"path":"wf2_vmode_m2.py","wf_fast_x":15}]' > wf2_vmode_pub_m2.out 2>&1
$P -W ignore wf2_vmode_pair.py 1000 427000 '{"m2": {"path":"wf_row_candidate_m2.py"}, "m2var0": {"path":"wf2_vmode_m2.py"}, "m2f15": {"path":"wf2_vmode_m2.py","wf_fast_x":15}}' m2a > wf2_vmode_pair_m2a.out 2>&1
$P -W ignore wf2_vmode_pair.py 1000 428000 '{"m2": {"path":"wf_row_candidate_m2.py"}, "m2f15": {"path":"wf2_vmode_m2.py","wf_fast_x":15}}' m2b > wf2_vmode_pair_m2b.out 2>&1
echo DONE > wf2_vmode_run2.done
