"""merge_endcut.py seed,seed,... - which cue source started the block that the stint end cuts (driver_mode_v2 default),
and whether the stint end is knowable from telemetry (lap, total_laps, lap_distance_m at the last rows)."""
import sys
import numpy as np
import fastsim as fs, gen
import merge_lib as ml
tr = fs.load_track()
for s in [int(x) for x in sys.argv[1].split(",")]:
    sc = gen.random_scenario(np.random.default_rng(s), tr, kind=None, idx=s)
    m = ml.fresh_v2({}); log = []
    def f(tel, ctx=None, _m=m, _log=log):
        o = _m.step(tel, ctx)
        _log.append((tel["time_s"], tel["lap"], tel["total_laps"], tel["lap_distance_m"], tel["speed_kmh"], o.get("lift_cue"), o.get("cue_reason")))
        return o
    fs.run(sc, tr, step_fn=f, record=False)
    k = len(log) - 1
    while k > 0 and log[k - 1][5]: k -= 1
    lapmax = max(x[3] for x in log if x[3] == x[3])
    print(s, sc.kind, "rows", len(log), "track len %.1f" % tr.n, "| cut block starts row", k, "reasons", sorted(set(x[6] for x in log[k:] if x[5])),
          "| last row: lap %s of %s, lap_d %.1f, v %.1f km/h" % log[-1][1:5], "| block start lap_d %.1f" % log[k][3])
