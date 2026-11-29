"""wf2_conform_hidreplay.py: the HID laps in the REAL test.py dynamics (simulate_trace / evaluate_scenario), never-cue and ours.
(1) energy split of the logged counter by row class: savable by a cue (throttle > 5, brake <= 1), booked whatever the cue
    (throttle <= 5, brake <= 1), never booked (brake > 1); public laps for comparison.
(2) each HID lap alone from its logged start SoC, counter as logged (row 0 books cum_energy[0]) and rebased, R x1.0 / x1.25.
(3) a lap-22 stand-in: hid_test_2 started at 6.5 % with counter steps scaled to the readme's 6.5 -> 2.02 % (0.2258 kWh).
(4) lowest start SoC at which the never-cue car keeps >= 392 V on the lap-21 / lap-22 laps (bisection).
(5) 22-lap stints stitched from the HID laps (1-9 hid_1, 10-20 hid_3, 21-22 hid_2), counter steps scaled per segment so the
    logged counter passes the HID anchors (lap 1 start 1.113, lap 10 start 2.7776, lap 21 start 4.633 kWh) and ends at
    2.02 % logged SoC; phases PHASE1..PHASE5 (PHASE4/5 = laps 15-22 at R x1.25). Variants:
      F1 counter starts at 1.113 kWh, soc0 77.917 (as the HID family logs it)
      F0 counter rebased to 0, soc0 77.917
      F2 counter from 0, soc0 100, same steps
      F3 counter from 0, soc0 100, steps scaled so the stint ends at 2.02 % from 100 % (the premise of DIARY 4.58 (a))
    scored by evaluate_scenario('hidden_stress_22lap', ir 1.25) for never-cue and ours, fastsim from the same CSV alongside."""
import os, glob, shutil, dataclasses, numpy as np, pandas as pd
import fastsim as fs, harness as h

HERE = os.path.dirname(os.path.abspath(__file__)); TMP = "/tmp/wf2_conform_hid"
off = fs.official(); cap = {}
def grab(name, ot, mt, os_, ms, pdir):
    cap.update(ot=ot, mt=mt, os=os_, ms=ms); return ""
off.plot_scenario_comparison = grab
track = fs.load_track(); tdf = off.load_clean_csv(os.path.join(fs.DATA, "track.csv"))
H = {k: off.load_clean_csv(glob.glob(os.path.join(fs.ROOT, "Data for HID opperation", "hid_test_%d*" % k))[0]) for k in (1, 2, 3)}
never = lambda t, k: {"lift_cue": 0}
def ours(): return off.load_team_strategy(os.path.join(HERE, "team_submission.py"))

print("(1) counter split by row class [kWh per lap]: savable thr>5&brk<=1 | booked-anyway thr<=5&brk<=1 | never booked brk>1")
def split(d):
    ce = d.cum_energy_kwh.values; dE = np.r_[0.0, np.diff(ce)]; thr = d.throttle_pct.values; brk = d.brake_pct.values > 1
    a = dE[(thr > 5) & ~brk].sum(); b = dE[(thr <= 5) & ~brk].sum(); c = dE[brk].sum()
    return a, b, c
for k, d in H.items():
    a, b, c = split(d); print("  hid_%d  %.4f | %.4f | %.4f   savable share %.3f" % (k, a, b, c, a / (a + b + c)))
for n, f, ir, w in fs.PUBLIC:
    df = off.load_clean_csv(os.path.join(fs.DATA, f)); s = np.array([split(df[df.lap == L]) for L in range(2, 23)])
    print("  %-17s mean %.4f | %.4f | %.4f   savable share %.3f" % (n, *s.mean(0), s[:, 0].sum() / s.sum()))

def sim(d, step, ir):
    tr, st = off.simulate_trace(d.reset_index(drop=True), tdf, step, ir_scale=ir)
    return tr, st

print("\n(2) single HID laps in simulate_trace (never-cue / ours): min v_term, sim SoC end, booked kWh vs logged lap kWh")
for k, d in H.items():
    lap_e = d.cum_energy_kwh.iloc[-1] - d.cum_energy_kwh.iloc[0]
    for reb in (False, True):
        dd = d.copy()
        if reb: dd["cum_energy_kwh"] = dd.cum_energy_kwh - dd.cum_energy_kwh.iloc[0]
        for ir in (1.0, 1.25):
            o = []
            for pn, stp in (("never", never), ("ours", ours())):
                tr, st = sim(dd, stp, ir)
                o.append("%s minV %.2f (row %d) socEnd %.3f booked %.4f" % (pn, st["min_v"], int(np.argmin(tr.bus_voltage_v.values)), tr.soc_pct.iloc[-1], tr.cum_energy_kwh.iloc[-1]))
            print("  hid_%d %-8s ir %.2f soc0 %.3f logged lap %.4f logged minV %.2f | %s" % (k, "rebased" if reb else "as-is", ir, d.soc_pct.iloc[0], lap_e, d.bus_voltage_v.min(), " | ".join(o)))

def lap22(soc0=6.5, soc1=2.02):
    d = H[2].copy(); dE = np.r_[0.0, np.diff(d.cum_energy_kwh.values)]
    dE *= ((soc0 - soc1) / 100 * 5.04) / dE.sum()
    d["cum_energy_kwh"] = np.cumsum(dE); d["soc_pct"] = soc0 - d.cum_energy_kwh / 5.04 * 100; d["lap"] = 22
    return d
print("\n(3) lap-22 stand-in (hid_test_2, 6.5 -> 2.02 % logged)")
d22 = lap22()
for ir in (1.0, 1.25):
    for pn, stp in (("never", never), ("ours", ours())):
        tr, st = sim(d22, stp, ir)
        print("  ir %.2f %-5s minV %.2f socEnd %.3f booked %.4f (logged 0.2258)" % (ir, pn, st["min_v"], tr.soc_pct.iloc[-1], tr.cum_energy_kwh.iloc[-1]))

print("\n(4) lowest start SoC at which never-cue keeps min v_term >= 392 V (counter rebased)")
def minv_at(d, s0, ir):
    dd = d.copy(); dd["cum_energy_kwh"] = dd.cum_energy_kwh - dd.cum_energy_kwh.iloc[0]
    dd["soc_pct"] = s0 + (dd.soc_pct - dd.soc_pct.iloc[0]); return sim(dd, never, ir)[1]["min_v"]
for name, d in (("hid_2 (lap 21)", H[2]), ("lap-22 stand-in", d22), ("hid_3 (lap 10)", H[3]), ("hid_1 (lap 1)", H[1])):
    for ir in (1.0, 1.25):
        lo, hi = 0.0, 30.0
        if minv_at(d, lo, ir) >= 392: print("  %-16s ir %.2f: passes even from 0 %%" % (name, ir)); continue
        for _ in range(22):
            mid = 0.5 * (lo + hi)
            if minv_at(d, mid, ir) >= 392: hi = mid
            else: lo = mid
        print("  %-16s ir %.2f: needs start SoC >= %.3f %% (logged start %.3f)" % (name, ir, hi, d.soc_pct.iloc[0]))

def phase(L):
    return "PHASE1_BASE" if L <= 5 else "PHASE2_RACE" if L <= 9 else "PHASE3_RACE" if L <= 14 else "PHASE4_NOISY_HIGH_IR" if L <= 20 else "PHASE5_LOW_SOC_ENDGAME"
def stitched(soc0, ce0, end_from=None):
    parts = []; t0 = 0.0
    anchors = {1: 1.113, 10: 2.7776, 21: 4.633, 23: (100 - 2.02) / 100 * 5.04}
    seg = [(1, 9, 1), (10, 20, 3), (21, 22, 2)]
    for a, b, src in seg:
        raw = [np.r_[0.0, np.diff(H[src].cum_energy_kwh.values)] for _ in range(a, b + 1)]
        tot = sum(r.sum() for r in raw); hi_anchor = anchors[b + 1] if b + 1 in anchors else anchors[23]
        f = (hi_anchor - anchors[a]) / tot
        for j, L in enumerate(range(a, b + 1)):
            d = H[src].copy(); n = len(d)
            d["time_s"] = t0 + np.arange(n) * 0.1; t0 = d["time_s"].iloc[-1] + 0.1
            d["lap"] = L; d["total_distance_m"] = (L - 1) * 993.85 + d["lap_distance_m"]; d["dE"] = raw[j] * f
            d["stint_phase"] = phase(L); parts.append(d)
    df = pd.concat(parts, ignore_index=True); dE = df.dE.values
    if end_from is not None: dE = dE * ((end_from - 2.02) / 100 * 5.04) / dE.sum()
    df["cum_energy_kwh"] = ce0 + np.cumsum(dE); df["soc_pct"] = soc0 - (df.cum_energy_kwh - ce0) / 5.04 * 100
    return df.drop(columns=["dE"])
print("\n(5) stitched 22-lap HID-family stints, REAL evaluate_scenario (hidden entry) | fastsim from the same CSV")
for tag, soc0, ce0, ef in (("F1", 77.917, 1.113, None), ("F0", 77.917, 0.0, None), ("F2", 100.0, 0.0, None), ("F3", 100.0, 0.0, 100.0)):
    df = stitched(soc0, ce0, ef)
    folder = os.path.join(TMP, tag); os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "BC_Hacks_hidden_judging_stress_test.csv"); df.to_csv(path, index=False)
    odf = off.load_clean_csv(path)
    print("%s: rows %d laps %d | logged soc %.3f -> %.3f, counter %.4f -> %.4f kWh (logged stint energy %.4f), logged min V %.1f" % (
        tag, len(odf), odf.lap.max(), odf.soc_pct.iloc[0], odf.soc_pct.iloc[-1], odf.cum_energy_kwh.iloc[0], odf.cum_energy_kwh.iloc[-1],
        odf.cum_energy_kwh.iloc[-1] - odf.cum_energy_kwh.iloc[0], odf.bus_voltage_v.min()))
    fsc = fs.load_scenario(os.path.basename(path), ir_scale=1.25, data_dir=folder)
    for pn in ("never", "ours"):
        r = dataclasses.asdict(off.evaluate_scenario("hidden_stress_22lap", odf, tdf, never if pn == "never" else ours(), ir_scale=1.25, plots_dir=folder)[0])
        mt = cap["mt"]; lapv = mt.groupby("lap").bus_voltage_v.min(); laps = mt.groupby("lap").soc_pct.first()
        st = fs.run(fsc, track, cues=[0] * fsc.n) if pn == "never" else fs.run(fsc, track, step_fn=h.fresh().step)
        fr = fs.score(fsc, track, st)
        print("   %-5s REAL %s | time %.2f->%.2f norm soc %.2f->%.2f minV %.2f events %d F1 %.3f score %.2f %s | fastsim %.2f" % (
            pn, r["failure_reason"], r["orig_time_s"], r["sim_time_s"], r["orig_final_soc_pct"], r["final_soc_pct"], r["min_voltage_v"],
            r["chatter_events"], r["spatial_f1"], r["score_total"], r["score_breakdown"], fr["total"]))
        print("         sim SoC at lap start 1/10/15/21/22: %s | lap min V 1/10/15/20/21/22: %s" % (
            " ".join("%.2f" % laps.get(L, np.nan) for L in (1, 10, 15, 21, 22)), " ".join("%.1f" % lapv.get(L, np.nan) for L in (1, 10, 15, 20, 21, 22))))
    shutil.rmtree(folder, ignore_errors=True)
