"""wf_conform_datainfo.py: properties of the public files as test.py loads them."""
import os, numpy as np
import fastsim as fs
off = fs.official()
for n, f, ir, w in fs.PUBLIC:
    raw = off.pd.read_csv(os.path.join(fs.DATA, f)) if False else None
    df = off.load_clean_csv(os.path.join(fs.DATA, f))
    ph = df["stint_phase"].astype(str).value_counts().to_dict() if "stint_phase" in df else None
    nan = {c: int(df[c].isna().sum()) for c in df.columns if df[c].isna().sum()}
    print(n, "rows", len(df), "lap", df.lap.min(), df.lap.max(), "soc0 %.3f socN %.3f" % (df.soc_pct.iloc[0], df.soc_pct.iloc[-1]),
          "cumE0 %.4f cumEN %.4f" % (df.cum_energy_kwh.iloc[0], df.cum_energy_kwh.iloc[-1]),
          "neg dP rows", int((df.dc_power_kw < 0).sum()), "neg dE rows", int((df.cum_energy_kwh.diff() < 0).sum()),
          "phases", ph, "NaN", nan, "brake>0&<=1", int(((df.brake_pct>0)&(df.brake_pct<=1)).sum()),
          "brake nonint", int((df.brake_pct != df.brake_pct.round()).sum()), "time diff min %.3f max %.3f" % (df.time_s.diff().min(), df.time_s.diff().max()))
    print("   cols", list(df.columns))
