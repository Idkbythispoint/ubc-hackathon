cd /workspace/bchacks/solution
P=wf2_derate_variant.py
C='"path":"'$P'","wf2_kb":1.0,"wf2_corr":true'
V='{"base":{}, "v0":{"path":"'$P'"}, "oab1":{'$C',"wf2_fc":1,"_orc":"v0","wf2_ka":1.0}, "oh3":{'$C',"wf2_fc":1,"_orc":"v0","wf2_ka":1.0,"wf2_hmax":3}, "oh6":{'$C',"wf2_fc":1,"_orc":"v0","wf2_ka":1.0,"wf2_hmax":6}, "c_h3":{'$C',"wf2_fc":2,"wf2_ka":1.0,"wf2_hmax":3}, "c_h5":{'$C',"wf2_fc":2,"wf2_ka":1.0,"wf2_hmax":5}, "c_h7":{'$C',"wf2_fc":2,"wf2_ka":1.0,"wf2_hmax":7}, "c_h5a05":{'$C',"wf2_fc":2,"wf2_ka":0.5,"wf2_hmax":5}}'
../.venv/bin/python -W ignore wf2_derate_ab.py $1 $2 $3 "$V" $4
