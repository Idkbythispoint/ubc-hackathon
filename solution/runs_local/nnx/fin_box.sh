cd /workspace/nnx/solution
P=/venv/main/bin/python
pkill -f "^/venv/main/bin/python -W ignore nnx_es.py"
sleep 5
R=runs_local/nnx
($P -W ignore nnx_eval.py m3 '{"es": "runs_local/nnx/es_m3/best.json"}' perfect,good,typical,tired 6200200 100 1 $R/fin_m3_es.json 14 > $R/fin_m3_es.log 2>&1;
 $P -W ignore nnx_eval.py m4 '{"teacher": "teacher"}' typical 6200200 12 1 $R/fin_det_check.json 14 > $R/fin_det_check.log 2>&1) &
$P -W ignore nnx_eval.py m4 '{"es": "runs_local/nnx/es_m4b/best.json", "es_last": "runs_local/nnx/es_m4b/last.json"}' perfect,good,typical,tired 6200200 100 1 $R/fin_m4_es.json 14 > $R/fin_m4_es.log 2>&1 &
$P -W ignore nnx_eval.py m2 '{"es": "runs_local/nnx/es_m2b/best.json", "es_last": "runs_local/nnx/es_m2b/last.json"}' perfect,good,typical,tired 6200200 100 1 $R/fin_m2_es.json 14 > $R/fin_m2_es.log 2>&1 &
wait
($P -W ignore nnx_eval.py m4 '{"teacher": "teacher", "bc": "runs_local/nnx/dag3_m4.json", "es": "runs_local/nnx/es_m4b/best.json"}' typical 5400000 100 1 $R/saf_m4.json 14 > $R/saf_m4.log 2>&1) &
($P -W ignore nnx_eval.py m2 '{"teacher": "teacher", "bc": "runs_local/nnx/dag2b_m2.json", "es": "runs_local/nnx/es_m2b/best.json"}' typical 5400000 100 1 $R/saf_m2.json 14 > $R/saf_m2.log 2>&1) &
($P -W ignore nnx_eval.py m3 '{"teacher": "teacher", "bc": "runs_local/nnx/dag1_m3.json", "es": "runs_local/nnx/es_m3/best.json"}' typical 5400000 100 1 $R/saf_m3.json 14 > $R/saf_m3.log 2>&1) &
wait
echo ALLDONE > $R/fin_box.done
