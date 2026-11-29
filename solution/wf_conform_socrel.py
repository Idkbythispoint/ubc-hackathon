"""wf_conform_socrel.py: how logged soc_pct relates to the logged energy counter (net vs gross), public and HID files,
and what the scorer's never-cue run books relative to the log."""
import os, glob, numpy as np, pandas as pd
import fastsim as fs
off = fs.official(); track = fs.load_track()
def rel(df, label):
    ce = df.cum_energy_kwh.values; soc = df.soc_pct.values
    gross = np.concatenate([[max(0, ce[0])], np.maximum(0, np.diff(ce))]).cumsum()
    net = ce
    e_net = soc - (100 - net / 5.04 * 100); e_gross = soc - (100 - gross / 5.04 * 100)
    print("%-28s end soc %.3f | net %.4f gross %.4f | max|soc-(100-net)| %.3f  max|soc-(100-gross)| %.3f  (end resid net %.3f gross %.3f)" % (
        label, soc[-1], net[-1], gross[-1], np.abs(e_net).max(), np.abs(e_gross).max(), e_net[-1], e_gross[-1]))
    return gross[-1]
for n, f, ir, w in fs.PUBLIC:
    df = off.load_clean_csv(os.path.join(fs.DATA, f)); g = rel(df, n)
    sc = fs.load_scenario(f, name=n, ir_scale=ir); b = fs.baseline(sc, track)
    E = (100 - b["norm_final_soc"]) / 100 * 5.04
    print("      scorer never-cue energy %.4f kWh = gross x %.4f ; final SoC %.2f, minV %.1f" % (E, E / g, b["norm_final_soc"], b["min_v"]))
for f in sorted(glob.glob(os.path.join(fs.ROOT, "Data for HID opperation", "*.csv"))):
    df = pd.read_csv(f); rel(df, os.path.basename(f)[:28])
