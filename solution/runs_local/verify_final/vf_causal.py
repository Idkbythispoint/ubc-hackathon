"""Verification helper: causality. Run a model on ds5 through test.py's simulate_trace twice: once as logged and
once with every row from K on perturbed (throttle, brake, current, power, g). Cues before row K must be identical."""
import os, sys, importlib.util, json
import numpy as np
SOL = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROOT = os.path.dirname(SOL)
os.chdir(os.path.join(ROOT, "Data for Algorithm"))
sys.path.insert(0, ROOT)
import test as T
f = sys.argv[1]; K = 7000
df = T.load_clean_csv("BC_Hacks_time_optimized.csv"); track = T.load_clean_csv("track.csv")
def run(d):
    spec = importlib.util.spec_from_file_location("team_strategy_%d" % np.random.randint(1e9), os.path.join(SOL, f))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    cues = []
    def fn(tel, tr):
        o = m.step(tel, tr); cues.append(int((o or {}).get("lift_cue", 0) > 0)); return o
    T.simulate_trace(d, track, fn, ir_scale=1.0)
    return np.array(cues)
a = run(df)
d2 = df.copy(); rng = np.random.default_rng(1)
for c in ("throttle_pct", "bus_current_a", "dc_power_kw", "g_lat", "g_long"):
    d2.loc[K:, c] = d2.loc[K:, c].values * rng.uniform(0.5, 1.5, len(d2) - K)
d2.loc[K:, "brake_pct"] = np.where(rng.random(len(d2) - K) < 0.1, 50.0, d2.loc[K:, "brake_pct"].values)
b = run(d2)
print(json.dumps({"file": f, "identical_before_K": bool((a[:K] == b[:K]).all()), "differ_after_K": int((a[K:] != b[K:]).sum())}))
