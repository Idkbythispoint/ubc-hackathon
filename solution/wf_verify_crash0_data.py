import sys, os, importlib.util, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
spec = importlib.util.spec_from_file_location("tpy", os.path.join(ROOT, "test.py")); t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
names = [n for n in dir(t) if 'load' in n.lower()]
print(names)
for f in sorted(os.listdir(os.path.join(ROOT, "Data for Algorithm"))):
    if f == "track.csv": continue
    df = t.load_clean_csv(os.path.join(ROOT, "Data for Algorithm", f)) 
    if df is None: print("no loader"); break
    c = df["bus_current_a"]; thr = df["throttle_pct"] > 5
    print(f, len(df), "nan", int(c.isna().sum()), "<=0", int((c <= 0).sum()), "<=0 on thr>5", int((c[thr] <= 0).sum()), "min", round(float(c.min()),1), "p1 thr", round(float(c[thr].quantile(0.01)),1), "phase" in " ".join(df.columns))
