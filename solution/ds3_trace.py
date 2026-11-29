"""ds3_trace.py - per lap: the logged driver's energy use and when the strategy is in row mode (public files)."""
import os, sys, importlib.util
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); DATA = os.path.join(ROOT, "Data for Algorithm")
spec = importlib.util.spec_from_file_location("official_test_tr", os.path.join(ROOT, "test.py")); off = importlib.util.module_from_spec(spec)
sys.modules["official_test_tr"] = off; spec.loader.exec_module(off)
tdf = off.load_clean_csv(os.path.join(DATA, "track.csv"))
strat = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "team_submission.py")
names = sys.argv[2].split(",") if len(sys.argv) > 2 else ["ds1_unmanaged", "ds3_hard_push", "ds5_time_optimal", "ds2_lift_coast"]
for name, fn, ir, w in off.PUBLIC_DATASETS:
    if name not in names: continue
    df = off.load_clean_csv(os.path.join(DATA, fn))
    sp = importlib.util.spec_from_file_location("strat_tr_" + name, strat); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    rm, pj = [], []
    def step(tel, trk):
        o = m.step(tel, trk); P = m._POLICY
        rm.append(1 if getattr(P, "row_mode", False) else 0); v = getattr(P, "proj_b", None); pj.append(float("nan") if v is None else float(v))
        return o
    tr, st = off.simulate_trace(df, tdf, step, ir_scale=ir)
    lap = df["lap"].values.astype(int); ce = df["cum_energy_kwh"].values
    e_lap = [100 * (ce[lap == L][-1] - ce[lap == L][0]) / 5.04 for L in range(1, lap.max() + 1)]
    rm = np.array(rm); pj = np.array(pj)
    print(name, "weight", w)
    print("  driver % per lap :", " ".join("%4.1f" % x for x in e_lap), "| total %.1f" % sum(e_lap))
    print("  row mode at lap end:", " ".join("%4d" % rm[lap == L][-1] for L in range(1, lap.max() + 1)))
    print("  projected no-cue finish:", " ".join("%4.0f" % pj[lap == L][-1] for L in range(1, lap.max() + 1)))
    print("  result: final soc %.2f, chatter %d, f1 %.3f, time %.1f" % (st["norm_final_soc"], st["chatter_events"], st["spatial_f1"], st["norm_time_s"]))
