#!/bin/bash
PY="/workspace/bchacks/.venv/bin/python -W ignore"
SRC=/workspace/bchacks
echo "start $(date)" > $SRC/solution/v9_chain.log
for t in v9 v9nof; do
  T=/tmp/v9_chain_$t
  rm -rf $T; mkdir -p $T/solution
  ln -s "$SRC/test.py" $T/test.py
  ln -s "$SRC/Data for Algorithm" "$T/Data for Algorithm"
  ln -s "$SRC/Data for HID opperation" "$T/Data for HID opperation"
  cp $SRC/solution/*.py $SRC/solution/*.json $T/solution/
  cp /tmp/wf2_vrow_pre_review.py $T/solution/team_submission_pre_review.py
  case $t in v9) F=cand_v9.py;; v9nof) F=cand_v9_nof.py;; esac
  cp $SRC/solution/$F $T/solution/team_submission.py
  cd $T/solution
  $PY final_check.py 300 > fc.out 2>&1
  $PY stitch_test.py > stitch.out 2>&1
  $PY scaled_ds1.py "[{}]" > scaled.out 2>&1
  $PY hid_playback.py > hid.out 2>&1
  WF_PATH=$T/solution/team_submission.py $PY wf_crash_data.py > crash.out 2>&1
  $PY wf_crash_fuzz.py 418000 > fuzz.out 2>&1
  cd $SRC
  $PY test.py --strategy $T/solution/team_submission.py --data-dir "Data for Algorithm" --plots-dir /tmp/v9_plots_$t --json-out /tmp/v9_official_$t.json > /tmp/v9_official_$t.out 2>&1
  echo "$t done $(date)" >> $SRC/solution/v9_chain.log
done
cd $SRC/solution
SEED0=540000 $PY review_check.py "[{}, {\"path\":\"cand_v9.py\"}, {\"path\":\"cand_v9_nof.py\"}]" 1500 700 700 > v9_gate.out 2>&1
echo done > v9_chain.flag
