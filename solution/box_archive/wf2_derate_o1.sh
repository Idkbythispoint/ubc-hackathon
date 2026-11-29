cd /workspace/bchacks/solution
P=wf2_derate_variant.py
V='{"base":{}, "v0":{"path":"'$P'"}, "oa1":{"path":"'$P'","wf2_fc":1,"_orc":"v0","wf2_ka":1.0,"wf2_corr":true}, "ob1":{"path":"'$P'","wf2_fc":1,"_orc":"v0","wf2_kb":1.0}, "oab1":{"path":"'$P'","wf2_fc":1,"_orc":"v0","wf2_ka":1.0,"wf2_kb":1.0,"wf2_corr":true}, "oab05":{"path":"'$P'","wf2_fc":1,"_orc":"v0","wf2_ka":0.5,"wf2_kb":0.5,"wf2_corr":true}, "ob2":{"path":"'$P'","wf2_fc":1,"_orc":"v0","wf2_kb":2.0}, "oab1i":{"path":"'$P'","wf2_fc":1,"_orc":"oab1","wf2_ka":1.0,"wf2_kb":1.0,"wf2_corr":true}}'
../.venv/bin/python -W ignore wf2_derate_ab.py $1 $2 $3 "$V" $4
