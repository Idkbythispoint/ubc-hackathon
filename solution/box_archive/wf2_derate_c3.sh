cd /workspace/bchacks/solution
P=wf2_derate_variant.py
C='"path":"'$P'","wf2_kb":1.0,"wf2_corr":true'
V='{"base":{}, "v0":{"path":"'$P'"}, "oab1":{'$C',"wf2_fc":1,"_orc":"v0","wf2_ka":1.0}, "oh10":{'$C',"wf2_fc":1,"_orc":"v0","wf2_ka":1.0,"wf2_hmax":10}, "oh14":{'$C',"wf2_fc":1,"_orc":"v0","wf2_ka":1.0,"wf2_hmax":14}, "c_h10":{'$C',"wf2_fc":2,"wf2_ka":1.0,"wf2_hmax":10}, "c_h10a05":{'$C',"wf2_fc":2,"wf2_ka":0.5,"wf2_hmax":10}, "c_obs":{'$C',"wf2_fc":2,"wf2_ka":1.0,"wf2_need_obs":5}, "c_obs05":{'$C',"wf2_fc":2,"wf2_ka":0.5,"wf2_need_obs":5}}'
../.venv/bin/python -W ignore wf2_derate_ab.py $1 $2 $3 "$V" $4
