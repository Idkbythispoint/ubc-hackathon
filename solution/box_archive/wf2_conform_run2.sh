#!/bin/bash
cd /workspace/bchacks/solution
PY="../.venv/bin/python -W ignore"
(
$PY wf2_conform_nancol.py 450200 3 > wf2_conform_nancol.out 2>&1
$PY wf2_conform_hidpolicy.py > wf2_conform_hidpolicy.out 2>&1
cd /workspace/bchacks && .venv/bin/python -W ignore test.py --strategy solution/wf2_conform_variant.py --data-dir "Data for Algorithm" --plots-dir /tmp/wf2_conform_plots --json-out /tmp/wf2_conform_variant.json > solution/wf2_conform_official_variant.out 2>&1
echo done > solution/wf2_conform_chain1.flag
) &
(
$PY wf2_conform_feasoff.py 453000 500 > wf2_conform_feasoff_453000.out 2>&1
$PY regret2.py 1000 451000 '{"base": {}, "row0": {"path": "wf2_conform_variant.py"}}' > wf2_conform_regret_451000.out 2>&1
$PY regret2.py 1000 452000 '{"base": {}, "row0": {"path": "wf2_conform_variant.py"}}' > wf2_conform_regret_452000.out 2>&1
$PY pubtest.py '[{}, {"path": "wf2_conform_variant.py"}]' > wf2_conform_pubtest.out 2>&1
echo done > wf2_conform_chain2.flag
) &
