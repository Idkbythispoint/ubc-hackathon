#!/bin/bash
# adversarial verification: re-run official test.py for team_submission + 4 random models
cd "/d/GPTcode/hackathon/BC Hacks - CSCU Partnership/Data for Algorithm"
one() {
  id=$1; f=$2
  ../.venv/Scripts/python.exe -W ignore ../test.py --strategy ../solution/$f --plots-dir ../solution/runs_local/verify_final/plots_$id --json-out ../solution/runs_local/verify_final/official_$id.json > ../solution/runs_local/verify_final/official_$id.txt 2>&1
  echo "$id done $(date +%T)"
}
export -f one
cat <<L | xargs -P 4 -n 2 bash -c 'one "$0" "$1"'
m1s team_submission.py
m3s driver_mode_v2.py
m4n nn_m4.py
m4n_bc nn_m4_bc.py
m3n nn_m3.py
L
echo ALLDONE
