#!/bin/bash
cd /workspace/bchacks/solution
PY="../.venv/bin/python -W ignore"
$PY wf2_vcrash_ident.py gen 400 430000 mix > wf2_vcrash_gen_430000.out 2>&1
$PY wf2_vcrash_ident.py gen 400 431000 mix > wf2_vcrash_gen_431000.out 2>&1
$PY wf2_vcrash_ident.py gen 150 433000 endgame > wf2_vcrash_gen_433000_endgame.out 2>&1
echo CHAIN_A_DONE > wf2_vcrash_chainA.done
