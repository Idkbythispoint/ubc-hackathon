#!/bin/bash
cd /workspace/bchacks/solution
nohup ../.venv/bin/python -W ignore wf2_conform_cmp.py 450100 6 24 > wf2_conform_cmp_450100.out 2>&1 &
echo started
