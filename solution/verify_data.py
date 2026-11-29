"""verify_data.py - facts about the data that the audited tools rely on (row period, far rows, lap starts)."""
import numpy as np
import hind_blocks2 as hb

for name in ("ds1_unmanaged", "ds5_time_optimal", "ds2_lift_coast"):
    off, row, df, tdf, f1v, laps, lap, dist = hb.load(name)
    dnb = np.array([off.lookup_track_context(tdf, float(x))["dist_to_next_brake_m"] for x in dist])
    far = dnb > 90.0
    t = df["time_s"].values.astype(float) if "time_s" in df.columns else None
    print(name, "rows", len(df), "laps", laps, "lap.max", int(df["lap"].max()), "rows/lap %.1f" % (len(df) / laps))
    if t is not None:
        dt = np.diff(t)
        print("  logged time_s diff: median %.4f mean %.4f min %.4f max %.4f" % (np.median(dt), dt.mean(), dt.min(), dt.max()))
    print("  far rows %d (%.1f/lap); dnb at first row of each lap: %s" % (far.sum(), far.sum() / laps,
          sorted(set(np.round(dnb[np.r_[0, np.flatnonzero(np.diff(lap) != 0) + 1]], 0)))))
    # approaches (maximal near runs) per lap and whether any lap boundary falls inside an approach
    e = np.diff(np.concatenate([[1], far.astype(int), [1]]))
    st = np.flatnonzero(e == -1); en = np.flatnonzero(e == 1)
    lb = np.flatnonzero(np.diff(lap) != 0) + 1
    inside = sum(1 for b in lb if np.any((st < b) & (en > b)))
    print("  near runs (approaches) %d, %.2f/lap; lap boundaries inside an approach: %d of %d" % (len(st), len(st) / laps, inside, len(lb)))
    # far runs lengths in rows
    ef = np.diff(np.concatenate([[0], far.astype(int), [0]]))
    fs = np.flatnonzero(ef == 1); fe = np.flatnonzero(ef == -1)
    print("  far run lengths (rows): min %d median %d max %d; single-row far runs %d" % ((fe - fs).min(), np.median(fe - fs), (fe - fs).max(), int(((fe - fs) == 1).sum())))
    # sim time per row: run the never-cue scorer trace
    tr, st_ = off.simulate_trace(df, tdf, lambda a, b: {"lift_cue": 0}, ir_scale=row[2])
    print("  never-cue sim time per row %.4f s (norm_time %.2f / rows*22/laps)" % (tr["time_s"].values[-1] / len(df), st_["norm_time_s"]))
