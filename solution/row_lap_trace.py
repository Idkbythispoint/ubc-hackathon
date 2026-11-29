"""row_lap_trace.py [strategy.py] [names] [cfg-json] - per lap in row mode: price, lift-window weight, seconds lost so far,
% saved so far, cue rows split by lift window / outside (public files, the scorer's own simulation)."""
import os, sys, json, importlib.util
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); DATA = os.path.join(ROOT, "Data for Algorithm")
spec = importlib.util.spec_from_file_location("official_test_rl", os.path.join(ROOT, "test.py")); off = importlib.util.module_from_spec(spec)
sys.modules["official_test_rl"] = off; spec.loader.exec_module(off)
tdf = off.load_clean_csv(os.path.join(DATA, "track.csv"))
strat = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "team_submission.py")
names = sys.argv[2].split(",") if len(sys.argv) > 2 else ["ds1_unmanaged", "ds5_time_optimal"]
cfg = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
for name, fn, ir, w in off.PUBLIC_DATASETS:
    if name not in names: continue
    df = off.load_clean_csv(os.path.join(DATA, fn))
    sp = importlib.util.spec_from_file_location("strat_rl_" + name, strat); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    m.CONFIG.update(cfg)
    rec = []
    def step(tel, trk):
        o = m.step(tel, trk); P = m._POLICY
        rec.append((P.row_price, max(P.row_w, getattr(P, 'row_w_sol', 0.0)), P.dt_lost, P.saved_kwh / 5.04 * 100, int(o.get("lift_cue", 0)), 1 if P.row_energy else 0, getattr(P, "proj_dt", 0.0)))
        return o
    base_tr, base_st = off.simulate_trace(df, tdf, lambda a, b: {"lift_cue": 0}, ir_scale=ir)
    tr, st = off.simulate_trace(df, tdf, step, ir_scale=ir)
    rec = np.array(rec); lap = df["lap"].values.astype(int)
    dnb = np.array([off.lookup_track_context(tdf, float(x))["dist_to_next_brake_m"] for x in df["lap_distance_m"].values])
    win = (dnb >= 10) & (dnb <= 85) & (df["brake_pct"].values == 0); thr = df["throttle_pct"].values > 5
    true_dt = tr["time_s"].values - base_tr["time_s"].values
    print(name, "| time lost %.2f s, final %.2f, never-cue final %.2f, chatter %d, f1 %.3f" % (st["norm_time_s"] - base_st["norm_time_s"], st["norm_final_soc"], base_st["norm_final_soc"], st["chatter_events"], st["spatial_f1"]))
    print("  lap  price  win_w  dt_est  dt_true  proj_dt  saved%  energy | window rows: all / on-throttle / cued on-throttle | cued outside window")
    for L in range(1, lap.max() + 1):
        k = lap == L; e = np.where(k)[0][-1]; c = rec[k, 4] > 0
        print("  %3d  %5.2f  %5.1f  %6.2f  %7.2f  %7.2f  %6.2f  %d | %4d / %4d / %4d | %4d" % (L, rec[e, 0], rec[e, 1], rec[e, 2], true_dt[e], rec[e, 6], rec[e, 3], rec[e, 5],
              win[k].sum(), (win[k] & thr[k]).sum(), (win[k] & thr[k] & c).sum(), (~win[k] & c).sum()))
