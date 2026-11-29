cd /workspace/bchacks/solution
md5sum wf2_derate_variant.py
P=wf2_derate_variant.py
../.venv/bin/python -W ignore wf2_derate_ab.py 24 461800 endgame,composite '{"base":{}, "v0":{"path":"'$P'"}}' > wf2_derate_ident_461800.out 2>&1
../.venv/bin/python -W ignore wf2_derate_fcacc.py 150 461600 endgame > wf2_derate_fcsplit_461600.out 2>&1
