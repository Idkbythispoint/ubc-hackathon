cd /workspace/nnx/solution
P=/venv/main/bin/python
R=runs_local/nnx
L=perfect,good,typical,tired
$P -W ignore nnx_eval.py m4 '{"teacher": "teacher", "bc": "runs_local/nnx/dag3_m4.json", "es_last": "runs_local/nnx/es_m4b/last.json"}' $L pub 0 5 $R/pubf_m4.json 14 > $R/pubf_m4.log 2>&1 &
$P -W ignore nnx_eval.py m2 '{"teacher": "teacher", "bc": "runs_local/nnx/dag2b_m2.json", "es_last": "runs_local/nnx/es_m2b/last.json"}' $L pub 0 5 $R/pubf_m2.json 14 > $R/pubf_m2.log 2>&1 &
$P -W ignore nnx_eval.py m3 '{"teacher": "teacher", "bc": "runs_local/nnx/dag1_m3.json", "es": "runs_local/nnx/es_m3/best.json"}' $L pub 0 5 $R/pubf_m3.json 14 > $R/pubf_m3.log 2>&1 &
wait
$P -W ignore nnx_eval.py m4p '{"teacher": "teacher", "bc": "runs_local/nnx/dag3_m4p.json"}' $L pub 0 5 $R/pubf_m4p.json 14 > $R/pubf_m4p.log 2>&1 &
$P -W ignore nnx_eval.py m2p '{"teacher": "teacher", "bc": "runs_local/nnx/dag2b_m2p.json"}' $L pub 0 5 $R/pubf_m2p.json 14 > $R/pubf_m2p.log 2>&1 &
wait
echo done > $R/pub_box.done
