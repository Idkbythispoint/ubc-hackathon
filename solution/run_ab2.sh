#!/bin/bash
# A/B job 2 on the box: shield options after the freshness fix (run from solution/)
../.venv/bin/python -W ignore review_check.py '[{},{"cur_ramp":0.5},{"cur_ramp":1.0},{"cur_ramp":1.0,"v_guard_margin":6},{"cur_ramp":1.0,"derate_bridge":true}]' 6000 3000 3000 > ab2.log 2> ab2.err
date > ab2.end
