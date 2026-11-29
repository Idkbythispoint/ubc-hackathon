cd /workspace/bchacks/solution
P=../.venv/bin/python
$P -W ignore pubtest.py '[{}, {"path":"wf_mode_variant.py"}, {"path":"wf_mode_variant.py","wf_fast_x":10}, {"path":"wf_mode_variant.py","wf_fast_x":15}, {"path":"wf_mode_variant.py","wf_fast_x":20}]' > wf2_vmode_pub.out 2>&1
$P -W ignore wf2_vmode_pair.py 1200 420000 '{"base": {}, "var0": {"path":"wf_mode_variant.py"}, "f10": {"path":"wf_mode_variant.py","wf_fast_x":10}, "f15": {"path":"wf_mode_variant.py","wf_fast_x":15}, "f20": {"path":"wf_mode_variant.py","wf_fast_x":20}}' b1 > wf2_vmode_pair_b1.out 2>&1
$P -W ignore wf2_vmode_pair.py 1200 422000 '{"base": {}, "f10": {"path":"wf_mode_variant.py","wf_fast_x":10}, "f15": {"path":"wf_mode_variant.py","wf_fast_x":15}, "f20": {"path":"wf_mode_variant.py","wf_fast_x":20}}' b2 > wf2_vmode_pair_b2.out 2>&1
echo DONE > wf2_vmode_run1.done
