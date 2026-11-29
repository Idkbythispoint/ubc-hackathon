"""wf_crash_datainfo: what the public files actually contain after test.py's loader (NaNs, laps, ranges)."""
import numpy as np
from wf_crash_common import T, TRACK, load, FILES
print("track rows", len(TRACK), "cols", list(TRACK.columns), "NaN", int(TRACK.isna().sum().sum()))
for nm in FILES:
    df, ir = load(nm)
    L = df["lap"]
    nan = {c: int(df[c].isna().sum()) for c in df.columns if df[c].isna().any()}
    d = df["lap_distance_m"]
    back = int((d.diff() < -50).sum()); lapch = int((L.diff() != 0).sum() - 1)
    neg = int((df["speed_kmh"] <= 0).sum())
    td = df["total_distance_m"]
    print(f"{nm:18s} rows {len(df)} laps {int(L.min())}..{int(L.max())} lapchanges {lapch} wraps {back} "
          f"lapd {d.min():.1f}..{d.max():.1f} totd0 {td.iloc[0]:.1f} soc0 {df['soc_pct'].iloc[0]:.2f} "
          f"speed<=0 {neg} cur {df['bus_current_a'].min():.0f}..{df['bus_current_a'].max():.0f} "
          f"cumjump>0.003 {int((df['cum_energy_kwh'].diff() > 0.003).sum())} NaN {nan} cols {len(df.columns)}")
    # lap change vs distance wrap alignment
    idx = np.where(np.diff(L.values) != 0)[0] + 1
    print("   lapd at lap change:", [round(float(d.iloc[k]), 1) for k in idx[:6]], " prev:", [round(float(d.iloc[k-1]), 1) for k in idx[:6]])
