"""wf2_vcrash_crash: build a data folder in /tmp/wf2_vcrash_crashdata that is the public data with
bus_current_a set to NaN on laps <l0>..<l1> of one file (default ds1, laps 8-9), for an end-to-end
run of the official test.py CLI. usage: wf2_vcrash_crash.py [file] [l0] [l1] [value]"""
import os, sys, shutil
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "Data for Algorithm")
DST = "/tmp/wf2_vcrash_crashdata"
fname = sys.argv[1] if len(sys.argv) > 1 else "BC_Hacks_unmanaged_energy.csv"
l0, l1 = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (8, 9)
val = float(sys.argv[4]) if len(sys.argv) > 4 else float("nan")
os.makedirs(DST, exist_ok=True)
for f in os.listdir(SRC):
    shutil.copy(os.path.join(SRC, f), DST)
df = pd.read_csv(os.path.join(SRC, fname))
m = (df["lap"] >= l0) & (df["lap"] <= l1)
df.loc[m, "bus_current_a"] = val
df.to_csv(os.path.join(DST, fname), index=False)
print("wrote", os.path.join(DST, fname), "rows changed", int(m.sum()), "value", val)
