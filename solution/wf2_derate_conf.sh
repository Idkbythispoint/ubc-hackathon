cd /workspace/bchacks/solution
P=wf2_derate_variant.py
C='"path":"'$P'","wf2_kb":1.0,"wf2_corr":true,"wf2_fc":2,"wf2_ka":1.0'
V='{"base":{}, "c_h3":{'$C',"wf2_hmax":3}, "c_obs":{'$C',"wf2_need_obs":5}}'
../.venv/bin/python -W ignore wf2_derate_ab.py 250 463000 endgame,composite "$V" wf2_derate_conf_463000.json > wf2_derate_conf_463000.out 2>&1
../.venv/bin/python -W ignore wf2_derate_ab.py 250 464000 endgame,composite "$V" wf2_derate_conf_464000.json > wf2_derate_conf_464000.out 2>&1
../.venv/bin/python -W ignore wf2_derate_ab.py 300 462000 mix "$V" wf2_derate_conf_462000.json > wf2_derate_conf_462000.out 2>&1
