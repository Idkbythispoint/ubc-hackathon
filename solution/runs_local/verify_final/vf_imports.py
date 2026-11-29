"""Verification helper: run each model file on one public stint through test.py's own simulate_trace,
then list third-party modules the strategy pulled in (beyond what test.py itself imports)."""
import os, sys, importlib.util, json
SOL = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROOT = os.path.dirname(SOL)
os.chdir(os.path.join(ROOT, "Data for Algorithm"))
sys.path.insert(0, ROOT)
import test as T
f = sys.argv[1]; stint = sys.argv[2] if len(sys.argv) > 2 else "ds1_unmanaged"
before = set(sys.modules)
spec = importlib.util.spec_from_file_location("team_strategy", os.path.join(SOL, f))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
import glob
csv = "BC_Hacks_unmanaged_energy.csv"
df = T.load_clean_csv(csv)
track = T.load_clean_csv("track.csv")
cues = []
def fn(tel, tr):
    assert "driver_lift" not in tel
    o = m.step(tel, tr); cues.append(int((o or {}).get("lift_cue", 0) > 0)); return o
T.simulate_trace(df, track, fn, ir_scale=1.0)
new = sorted({k.split(".")[0] for k in set(sys.modules) - before})
bad = [k for k in new if k in ("torch", "numba", "scipy", "sklearn", "jax", "tensorflow", "onnxruntime", "llvmlite")]
print(json.dumps({"file": f, "new_top_modules": new, "forbidden": bad, "rows": len(cues), "cue_rows": sum(cues)}))
