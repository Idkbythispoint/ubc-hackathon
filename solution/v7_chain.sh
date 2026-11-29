#!/bin/bash
PY="/workspace/bchacks/.venv/bin/python -W ignore"
SRC=/workspace/bchacks
cd $SRC/solution
until [ -f v7_abl.flag ] && [ -f v7_side.flag ]; do sleep 20; done
echo "chain start $(date)" > v7_chain.log
SEED0=520000 $PY review_check.py "[{}, {\"path\":\"cand_v7.py\"}, {\"path\":\"cand_v7_nof.py\"}, {\"path\":\"cand_v7_nok.py\"}]" 1500 700 700 > v7_gate.out 2>&1; echo "gate done $(date)" >> v7_chain.log
for t in v7 nof nok; do
  T=/tmp/v7_chain_$t
  rm -rf $T; mkdir -p $T/solution
  ln -s "$SRC/test.py" $T/test.py
  ln -s "$SRC/Data for Algorithm" "$T/Data for Algorithm"
  ln -s "$SRC/Data for HID opperation" "$T/Data for HID opperation"
  cp $SRC/solution/*.py $SRC/solution/*.json $T/solution/
  cp /tmp/wf2_vrow_pre_review.py $T/solution/team_submission_pre_review.py
  case $t in v7) F=cand_v7.py;; nof) F=cand_v7_nof.py;; nok) F=cand_v7_nok.py;; esac
  cp $SRC/solution/$F $T/solution/team_submission.py
  cd $T/solution
  $PY final_check.py 300 > fc.out 2>&1
  $PY stitch_test.py > stitch.out 2>&1
  $PY scaled_ds1.py "[{}]" > scaled.out 2>&1
  $PY hid_playback.py > hid.out 2>&1
  cd $SRC
  $PY test.py --strategy $T/solution/team_submission.py --data-dir "Data for Algorithm" --plots-dir /tmp/v7_plots_$t --json-out /tmp/v7_official_$t.json > /tmp/v7_official_$t.out 2>&1
  echo "$t chain done $(date)" >> $SRC/solution/v7_chain.log
done
cd /tmp/v7_chain_v7/solution && $PY wf_crash_fuzz.py 418000 > fuzz.out 2>&1
echo done > $SRC/solution/v7_chain.flag
echo "CHAIN ALL DONE $(date)" >> $SRC/solution/v7_chain.log
