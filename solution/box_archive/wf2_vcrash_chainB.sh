#!/bin/bash
cd /workspace/bchacks/solution
PY="../.venv/bin/python -W ignore"
$PY wf2_vcrash_ident.py fixed > wf2_vcrash_fixed.out 2>&1
$PY wf2_vcrash_adv.py > wf2_vcrash_adv.out 2>&1
$PY wf2_vcrash_off.py 6 4 > wf2_vcrash_off.out 2>&1
cd /workspace/bchacks
for v in team_submission wf_crash_variant wf_crash_variant2 wf_crash_variant4 wf_crash_variant_all; do
  .venv/bin/python -W ignore test.py --strategy solution/$v.py --data-dir "Data for Algorithm" --plots-dir /tmp/wf2_vcrash_plots_$v --json-out /tmp/wf2_vcrash_pub_$v.json > /tmp/wf2_vcrash_cli_pub_$v.out 2>&1 &
done
wait
for s in 432000 432500; do
  for v in team_submission wf_crash_variant wf_crash_variant2 wf_crash_variant4 wf_crash_variant_all; do
    .venv/bin/python -W ignore test.py --strategy solution/$v.py --data-dir /tmp/wf2_vcrash_hidden/$s --hidden-only --plots-dir /tmp/wf2_vcrash_hplots_${s}_$v --json-out /tmp/wf2_vcrash_hid_${s}_$v.json > /tmp/wf2_vcrash_cli_hid_${s}_$v.out 2>&1 &
  done
done
wait
.venv/bin/python -W ignore solution/wf2_vcrash_crash.py > /tmp/wf2_vcrash_crashprep.out 2>&1
for v in team_submission wf_crash_variant wf_crash_variant_all; do
  .venv/bin/python -W ignore test.py --strategy solution/$v.py --data-dir /tmp/wf2_vcrash_crashdata --plots-dir /tmp/wf2_vcrash_cplots_$v --json-out /tmp/wf2_vcrash_crash_$v.json > /tmp/wf2_vcrash_cli_crash_$v.out 2>&1 &
done
wait
echo CHAIN_B_DONE > solution/wf2_vcrash_chainB.done
