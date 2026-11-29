#!/bin/bash
# official test.py (public stints, no pedal key) for every model file, 4 at a time, own plots dir per model
cd "/d/GPTcode/hackathon/BC Hacks - CSCU Partnership/Data for Algorithm"
one() {
  id=$1; f=$2
  ../.venv/Scripts/python.exe -W ignore ../test.py --strategy ../solution/$f --plots-dir ../solution/runs_local/final/official_plots/$id --json-out ../solution/runs_local/final/official_$id.json > ../solution/runs_local/final/official_$id.txt 2>&1
  echo "$id done $(date +%T)"
}
export -f one
cat <<L | xargs -P 4 -n 2 bash -c 'one "$0" "$1"'
m1s team_submission.py
m1n_bc nn_perfect_bc.py
m1n nn_perfect.py
m2s model2_human.py
m2s_p model2_human_pedal.py
m2n nn_m2.py
m2n_bc nn_m2_bc.py
m2n_p nn_m2_pedal_bc.py
m3s driver_mode_v2.py
m3n nn_m3.py
m3n_bc nn_m3_bc.py
m4s model4_human.py
m4s_p model4_human_pedal.py
m4n nn_m4.py
m4n_bc nn_m4_bc.py
m4n_p nn_m4_pedal_bc.py
L
echo ALLDONE
