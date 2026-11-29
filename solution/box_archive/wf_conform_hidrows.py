"""wf_conform_hidrows.py: where the logged energy sits in the HID laps vs a public lap (braking rows, coasting rows)."""
import os, glob, numpy as np, pandas as pd
import fastsim as fs
off = fs.official()
def show(df, label):
    ce = df.cum_energy_kwh.values; dE = np.r_[0, np.diff(ce)]; p = df.dc_power_kw.values
    brk = df.brake_pct.values > 1; thr = df.throttle_pct.values
    pint = np.r_[0, p[1:] * 0.1 / 3600]   # power x dt of the row itself
    pprev = np.r_[0, p[:-1] * 0.1 / 3600] # power x dt of the previous row
    print("%-26s rows %d | sum dE %.4f, sum P*dt (same row) %.4f, (prev row) %.4f | dE on brake>1 rows %.4f (%.0f%%), P*dt on brake rows %.4f | corr(dE, P same) %.3f corr(dE, P prev) %.3f" % (
        label, len(df), dE.sum(), pint.sum(), pprev.sum(), dE[brk].sum(), 100 * dE[brk].sum() / max(1e-9, dE.sum()), pint[brk].sum(),
        np.corrcoef(dE[1:], p[1:])[0, 1], np.corrcoef(dE[1:], p[:-1])[0, 1]))
for f in sorted(glob.glob(os.path.join(fs.ROOT, "Data for HID opperation", "*.csv"))):
    show(off.load_clean_csv(f), os.path.basename(f)[:26])
for n, f, ir, w in fs.PUBLIC:
    df = off.load_clean_csv(os.path.join(fs.DATA, f)); show(df[df.lap == 21].reset_index(drop=True), n + " lap21")
d = off.load_clean_csv(glob.glob(os.path.join(fs.ROOT, "Data for HID opperation", "hid_test_2*"))[0])
ce = d.cum_energy_kwh.values; d["dE_Wh"] = np.r_[0, np.diff(ce)] * 1000
print(d.loc[(d.brake_pct > 1)].head(12)[["time_s", "lap_distance_m", "speed_kmh", "throttle_pct", "brake_pct", "dc_power_kw", "bus_current_a", "cum_energy_kwh", "dE_Wh"]].to_string())
