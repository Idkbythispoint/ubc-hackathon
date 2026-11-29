import sys, glob, pandas as pd
sys.path.insert(0, "..")
import test as T
for f in sorted(glob.glob("../Data for Algorithm/BC_*.csv")):
    df = T.load_clean_csv(f)
    lap = df["lap"].values; d = df["lap_distance_m"].values
    ch = [i for i in range(1, len(df)) if lap[i] != lap[i-1]]
    wr = [i for i in range(1, len(df)) if d[i] < d[i-1] - 10]
    back = [i for i in ch if lap[i] < lap[i-1]]
    gaps = [ch[j]-ch[j-1] for j in range(1, len(ch))]
    cols = [c for c in df.columns if "phase" in c.lower()]
    print(f.split("/")[-1], "rows", len(df), "lapmin", lap.min(), "lapmax", lap.max(), "changes", len(ch), "wraps", len(wr),
          "change==wrap", ch == wr, "backwards", len(back), "min gap", min(gaps) if gaps else None, "phasecols", cols,
          "nan lap", int(pd.isna(df["lap"]).sum()))
