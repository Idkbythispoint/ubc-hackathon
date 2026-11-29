cd /workspace/bchacks/solution
P=wf2_derate_variant.py
../.venv/bin/python -W ignore wf2_derate_fcacc.py 100 460300 endgame > wf2_derate_fcacc_460300.out 2>&1
V='{"base":{}, "v0":{"path":"'$P'"}, "oab1":{"path":"'$P'","wf2_fc":1,"_orc":"v0","wf2_ka":1.0,"wf2_kb":1.0,"wf2_corr":true}, "c_a1":{"path":"'$P'","wf2_fc":2,"wf2_ka":1.0,"wf2_kb":1.0,"wf2_corr":true}, "c_a05":{"path":"'$P'","wf2_fc":2,"wf2_ka":0.5,"wf2_kb":1.0,"wf2_corr":true}, "c_a15":{"path":"'$P'","wf2_fc":2,"wf2_ka":1.5,"wf2_kb":1.0,"wf2_corr":true}, "c_a1d1":{"path":"'$P'","wf2_fc":2,"wf2_ka":1.0,"wf2_kb":1.0,"wf2_corr":true,"wf2_dmode":1}, "c_a1nc":{"path":"'$P'","wf2_fc":2,"wf2_ka":1.0,"wf2_kb":1.0}}'
../.venv/bin/python -W ignore wf2_derate_ab.py $1 $2 $3 "$V" $4
