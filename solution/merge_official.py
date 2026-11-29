"""merge_official.py - driver_mode_v2.py through test.py's own functions (load_team_strategy per stint, simulate_trace,
evaluate_scenario): driver rules on the official trace clock, and the per-stint reset check."""
import os, sys, json
import numpy as np
import fastsim as fs
import merge_lib as ml
off = fs.official()
D = os.path.join(fs.ROOT, "Data for Algorithm")
tdf = off.load_clean_csv(os.path.join(D, "track.csv"))
out = {}
for name, fn, ir, w in off.PUBLIC_DATASETS:
    df = off.load_clean_csv(os.path.join(D, fn))
    step = off.load_team_strategy(ml.V2)
    tr, stt = off.simulate_trace(df, tdf, step, ir_scale=ir)
    q = ml.rules(tr["lift_cue"].values, tr["time_s"].values, tr["lap"].values)
    print("%-17s rules on test.py trace: %s" % (name, {k: v for k, v in q.items()}))
    out[name] = q
# reset: one module, ds1 then ds5 (clock restarts), against a fresh module on ds5
step = off.load_team_strategy(ml.V2)
res = []
for name, fn, ir, w in [off.PUBLIC_DATASETS[0], off.PUBLIC_DATASETS[4]]:
    df = off.load_clean_csv(os.path.join(D, fn))
    tr, stt = off.simulate_trace(df, tdf, step, ir_scale=ir)
    res.append(tr["lift_cue"].values.copy())
df = off.load_clean_csv(os.path.join(D, off.PUBLIC_DATASETS[4][1]))
tr5, _ = off.simulate_trace(df, tdf, off.load_team_strategy(ml.V2), ir_scale=off.PUBLIC_DATASETS[4][2])
print("reset check: ds5 after ds1 in one module equals a fresh module:", bool((res[1] == tr5["lift_cue"].values).all()),
      "| differing rows", int((res[1] != tr5["lift_cue"].values).sum()))
json.dump(out, open(os.path.join(ml.HERE, "runs_local", "merge_official_rules.json"), "w"), default=float)
