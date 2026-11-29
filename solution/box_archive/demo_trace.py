"""demo_trace.py <scenario> <strategy.py> <out.npz>: both runs of one public scenario through test.py's own simulate_trace
(no-cue baseline and the strategy), row by row, plus the scorer's result for the end card of the demo video."""
import os, sys, json, importlib.util, dataclasses
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); DATA = os.path.join(ROOT, "Data for Algorithm")
spec = importlib.util.spec_from_file_location("official_test", os.path.join(ROOT, "test.py")); off = importlib.util.module_from_spec(spec)
sys.modules["official_test"] = off; spec.loader.exec_module(off)
off.plot_scenario_comparison = lambda *a, **k: ""
name, strat, out = sys.argv[1], sys.argv[2], sys.argv[3]
row = [s for s in off.PUBLIC_DATASETS if s[0] == name][0]
_, filename, ir_scale, weight = row
df = off.load_clean_csv(os.path.join(DATA, filename)); tdf = off.load_clean_csv(os.path.join(DATA, "track.csv"))
sp = importlib.util.spec_from_file_location("team_strategy_demo", strat); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
REASONS = ["", "lift", "row", "derate", "hold", "limp", "start"]
reason, rowmode = [], []
def step(tel, trk):
    o = m.step(tel, trk)
    r = o.get("cue_reason", "") if o.get("lift_cue") else ""
    reason.append(REASONS.index(r) if r in REASONS else 1)
    rowmode.append(1 if getattr(m._POLICY, "row_mode", False) else 0)
    return o
o_tr, o_st = off.simulate_trace(df, tdf, lambda tel, trk: {"lift_cue": 0}, ir_scale=ir_scale)
m_tr, m_st = off.simulate_trace(df, tdf, step, ir_scale=ir_scale)
reason, rowmode = np.array(reason), np.array(rowmode)          # recorded during the strategy run only
m2 = importlib.util.module_from_spec(sp); sp.loader.exec_module(m2)
res = dataclasses.asdict(off.evaluate_scenario(name, df, tdf, m2.step, ir_scale=ir_scale, plots_dir="/tmp")[0])
print(json.dumps({k: res[k] for k in res if k != "score_breakdown"}, default=str)); print(res["score_breakdown"]); print(list(m_tr.columns))
np.savez_compressed(out, t_o=o_tr["time_s"].values, t_m=m_tr["time_s"].values, lap=df["lap"].values.astype(int), lapd=df["lap_distance_m"].values,
                    v_o=o_tr["speed_kmh"].values, v_m=m_tr["speed_kmh"].values, soc_o=o_tr["soc_pct"].values, soc_m=m_tr["soc_pct"].values,
                    volt_o=o_tr["bus_voltage_v"].values, volt_m=m_tr["bus_voltage_v"].values, cue=m_tr["lift_cue"].values.astype(int),
                    brake=df["brake_pct"].values, reason=reason, rowmode=rowmode,
                    trk_d=tdf["lap_distance_m"].values, trk_x=tdf["pos_x_m"].values, trk_z=tdf["pos_z_m"].values, trk_bz=tdf["braking_zone"].values,
                    res=json.dumps(res, default=str), name=name, o_soc=o_st["norm_final_soc"], m_soc=m_st["norm_final_soc"],
                    o_minv=o_st["min_v"], m_minv=m_st["min_v"], o_time=o_st["norm_time_s"], m_time=m_st["norm_time_s"])
