"""wf_conform_hidratio.py: on the three public HID laps (the organizers' own lap generator, phases HID_TEST_*),
how much energy does the scorer's never-cue run book relative to the logged lap energy, and how does its
terminal voltage compare to the logged voltage when started from the logged SoC? Also the same ratio per lap for
the public files and for generated endgame stints (gen.py), for comparison."""
import os, glob, numpy as np, pandas as pd
import fastsim as fs, gen
off = fs.official(); track = fs.load_track()
def lapwise(sc, rec, lapsel=None):
    lap = np.array(sc.lap); dE = np.array(sc.dE)
    out = []
    for L in sorted(set(lap.tolist())):
        m = lap == L
        out.append((L, dE[m].sum(), None))
    return out
print("HID files (never-cue, single lap, ir as phase name suggests):")
for f in sorted(glob.glob(os.path.join(fs.ROOT, "Data for HID opperation", "*.csv"))):
    df = off.load_clean_csv(f)
    ir = 1.0 if "NOMINAL" in str(df.stint_phase.iloc[0]) else 1.25
    sc = fs.Scenario(df, name=os.path.basename(f), ir_scale=ir)
    st = fs.run(sc, track, cues=[0] * sc.n, record=True)
    booked = st["norm_energy_kwh"] / (22.0 / sc.logged_laps)
    ce = df.cum_energy_kwh.values; gross_lap = np.maximum(0, np.diff(ce)).sum(); net_lap = ce[-1] - ce[0]
    print("  %-28s ir %.2f rows %d | neg dc_power rows %d, neg dE rows %d, brake>1 rows with dE>0 %d | logged lap net %.4f gross(excl row0) %.4f | scorer booked %.4f (incl row0 cum %.3f) -> booked excl row0 / gross %.4f"
          % (os.path.basename(f), ir, len(df), int((df.dc_power_kw < 0).sum()), int((np.diff(ce) < 0).sum()),
             int(((df.brake_pct.values[1:] > 1) & (np.diff(ce) > 0)).sum()), net_lap, gross_lap, booked, ce[0], (booked - ce[0]) / gross_lap))
    print("      logged min V %.2f | scorer min v_term %.2f (soc0 %.3f; note row 0 books cum_energy[0]=%.3f kWh so sim SoC drops %.1f points at row 0)"
          % (df.bus_voltage_v.min(), st["min_v"], df.soc_pct.iloc[0], ce[0], ce[0] / 5.04 * 100))
    # same, but without the row-0 double count: start counter at 0
    df2 = df.copy(); df2["cum_energy_kwh"] = df2.cum_energy_kwh - df2.cum_energy_kwh.iloc[0]
    sc2 = fs.Scenario(df2, name="x", ir_scale=ir); st2 = fs.run(sc2, track, cues=[0] * sc2.n, record=True)
    v = st2["rec"]["volt"]; lv = df.bus_voltage_v.values
    print("      counter rebased to 0: scorer min v_term %.2f, booked/gross %.4f, mean(v_term - logged V) on rows with |I|>20: %.2f V"
          % (st2["min_v"], st2["norm_energy_kwh"] / (22.0 / sc2.logged_laps) / gross_lap, float(np.mean((v - lv)[np.abs(df.bus_current_a.values) > 20]))))
print("Public files, scorer never-cue booked / logged gross, whole stint:")
for sc in fs.load_public():
    b = fs.baseline(sc, track); print("  %-18s %.4f" % (sc.name, b["norm_energy_kwh"] / sum(sc.dE)))
print("Generated stints (gen.py), never-cue booked / gross, by kind:")
for kind in ("single", "composite", "endgame"):
    r = []; g = []
    for s in range(320000, 320030):
        sc = gen.random_scenario(np.random.default_rng(s), track, kind=kind, idx=s); b = fs.baseline(sc, track)
        r.append(b["norm_energy_kwh"] / sum(sc.dE)); g.append(sum(sc.dE))
    print("  %-9s n 30 ratio min %.4f med %.4f max %.4f | gross kWh min %.3f med %.3f max %.3f" % (kind, min(r), np.median(r), max(r), min(g), np.median(g), max(g)))
