#!/bin/bash
# wf2_vrow robustness chain in mirror trees under /tmp (base and candidate), plus official test.py.
PY="/workspace/bchacks/.venv/bin/python -W ignore"
SRC=/workspace/bchacks
for t in base cand; do
  T=/tmp/wf2_vrow_chain_$t
  rm -rf $T; mkdir -p $T/solution
  ln -s "$SRC/test.py" $T/test.py
  ln -s "$SRC/Data for Algorithm" "$T/Data for Algorithm"
  ln -s "$SRC/Data for HID opperation" "$T/Data for HID opperation"
  cp $SRC/solution/*.py $SRC/solution/*.json $T/solution/
  cp /tmp/wf2_vrow_pre_review.py $T/solution/team_submission_pre_review.py
  if [ $t = cand ]; then cp $SRC/solution/wf_row_candidate_m2.py $T/solution/team_submission.py; fi
  md5sum $T/solution/team_submission.py
done
echo "chain start $(date)" > /tmp/wf2_vrow_chain.log
for t in base cand; do
  cd /tmp/wf2_vrow_chain_$t/solution
  $PY final_check.py 300 > fc.out 2>&1
  $PY stitch_test.py > stitch.out 2>&1
  $PY scaled_ds1.py '[{}]' > scaled.out 2>&1
  $PY hid_playback.py > hid.out 2>&1
  echo "$t chain done $(date)" >> /tmp/wf2_vrow_chain.log
done
cd $SRC
for t in base cand; do
  $PY test.py --strategy /tmp/wf2_vrow_chain_$t/solution/team_submission.py --data-dir "Data for Algorithm" --plots-dir /tmp/wf2_vrow_plots_$t --json-out /tmp/wf2_vrow_official_$t.json > /tmp/wf2_vrow_official_$t.out 2>&1
done
echo "official done $(date)" >> /tmp/wf2_vrow_chain.log
for t in base cand; do
  cd /tmp/wf2_vrow_chain_$t/solution
  $PY wf_crash_fuzz.py 418000 > fuzz.out 2>&1
done
echo "CHAIN ALL DONE $(date)" >> /tmp/wf2_vrow_chain.log
