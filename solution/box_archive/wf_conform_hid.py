"""wf_conform_hid.py: actual SoC / voltage / energy figures of the three public HID laps vs the readme's description."""
import glob, os, numpy as np, pandas as pd
import fastsim as fs
for f in sorted(glob.glob(os.path.join(fs.ROOT, "Data for HID opperation", "*.csv"))):
    d = pd.read_csv(f)
    ocv = np.array([fs.ocv(s) for s in d.soc_pct]); I = d.bus_current_a.values
    m = np.abs(I) > 20; R = np.median((ocv[m] - d.bus_voltage_v.values[m]) / I[m])
    print(os.path.basename(f), "lap", d.lap.unique(), "phase", d.stint_phase.unique(), "rows", len(d),
          "soc %.3f -> %.3f" % (d.soc_pct.iloc[0], d.soc_pct.iloc[-1]), "lap energy %.4f kWh" % (d.cum_energy_kwh.iloc[-1] - d.cum_energy_kwh.iloc[0]),
          "logged minV %.2f maxV %.2f" % (d.bus_voltage_v.min(), d.bus_voltage_v.max()), "implied R %.3f ohm" % R,
          "time %.1f s" % d.time_s.iloc[-1])
