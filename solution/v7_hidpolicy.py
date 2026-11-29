"""wf2_conform_hidpolicy.py: the policy on the HID-family stitched stints (builders as in wf2_conform_hidreplay.py; A = round-1
unscaled stitch: soc0 77.917, counter from 1.113, raw HID steps).  (a) fastsim: k_pow, k_fast, row_mode, price at each lap start
for ours; (b) REAL evaluate_scenario (hidden entry) for ours and the row-0 variant (wf2_conform_variant.py) on A, F1, F0, F3."""
import os, glob, shutil, dataclasses, numpy as np, pandas as pd
import fastsim as fs, harness as h
HERE = os.path.dirname(os.path.abspath(__file__)); TMP = "/tmp/v7_hidpol"
off = fs.official(); off.plot_scenario_comparison = lambda *a, **k: ""
track = fs.load_track(); tdf = off.load_clean_csv(os.path.join(fs.DATA, "track.csv"))
H = {k: off.load_clean_csv(glob.glob(os.path.join(fs.ROOT, "Data for HID opperation", "hid_test_%d*" % k))[0]) for k in (1, 2, 3)}
def phase(L):
    return "PHASE1_BASE" if L <= 5 else "PHASE2_RACE" if L <= 9 else "PHASE3_RACE" if L <= 14 else "PHASE4_NOISY_HIGH_IR" if L <= 20 else "PHASE5_LOW_SOC_ENDGAME"
def stitched(soc0, ce0, end_from=None, anchored=True):
    parts = []; t0 = 0.0
    anchors = {1: 1.113, 10: 2.7776, 21: 4.633, 23: (100 - 2.02) / 100 * 5.04}
    for a, b, src in ((1, 9, 1), (10, 20, 3), (21, 22, 2)):
        raw = [np.r_[0.0, np.diff(H[src].cum_energy_kwh.values)] for _ in range(a, b + 1)]
        tot = sum(r.sum() for r in raw); hi_anchor = anchors[b + 1] if b + 1 in anchors else anchors[23]
        f = (hi_anchor - anchors[a]) / tot if anchored else 1.0
        for j, L in enumerate(range(a, b + 1)):
            d = H[src].copy(); n = len(d)
            d["time_s"] = t0 + np.arange(n) * 0.1; t0 = d["time_s"].iloc[-1] + 0.1
            d["lap"] = L; d["total_distance_m"] = (L - 1) * 993.85 + d["lap_distance_m"]; d["dE"] = raw[j] * f
            d["stint_phase"] = phase(L); parts.append(d)
    df = pd.concat(parts, ignore_index=True); dE = df.dE.values
    if end_from is not None: dE = dE * ((end_from - 2.02) / 100 * 5.04) / dE.sum()
    df["cum_energy_kwh"] = ce0 + np.cumsum(dE); df["soc_pct"] = soc0 - (df.cum_energy_kwh - ce0) / 5.04 * 100
    return df.drop(columns=["dE"])
VAR = os.path.join(HERE, "wf2_conform_variant.py")
for tag, args in (("A", (77.917, 1.113, None, False)), ("F1", (77.917, 1.113, None, True)), ("F0", (77.917, 0.0, None, True)), ("F3", (100.0, 0.0, 100.0, True))):
    df = stitched(*args)
    folder = os.path.join(TMP, tag); os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "BC_Hacks_hidden_judging_stress_test.csv"); df.to_csv(path, index=False)
    odf = off.load_clean_csv(path); fsc = fs.load_scenario(os.path.basename(path), ir_scale=1.25, data_dir=folder)
    print("%s: logged soc %.3f -> %.3f, counter %.4f -> %.4f" % (tag, odf.soc_pct.iloc[0], odf.soc_pct.iloc[-1], odf.cum_energy_kwh.iloc[0], odf.cum_energy_kwh.iloc[-1]))
    m = h.fresh(); P = m._POLICY; snap = {}; lastlap = [0]
    def step(t, k):
        if t["lap"] != lastlap[0]:
            snap[t["lap"]] = (P.k_pow, P.k_fast, P.row_mode, getattr(P, "price", float("nan")), t["soc_pct"])
            lastlap[0] = t["lap"]
        return m.step(t, k)
    st = fs.run(fsc, track, step_fn=step); r = fs.score(fsc, track, st)
    print("   fastsim ours %.2f %s | k_pow/k_fast/row_mode/price/sim-soc at lap start: %s" % (r["total"], r["fails"], "; ".join(
        "L%d %.2f/%.2f/%d/%.2f/%.1f" % (L, *snap[L][:2], int(snap[L][2]), snap[L][3], snap[L][4]) for L in (2, 5, 10, 15, 20, 22) if L in snap)))
    for name, p in (("ours", os.path.join(HERE, "team_submission.py")), ("v7nof", os.path.join(HERE, "cand_v7_nof.py")), ("v7", os.path.join(HERE, "cand_v7.py"))):
        res = dataclasses.asdict(off.evaluate_scenario("hidden_stress_22lap", odf, tdf, off.load_team_strategy(p), ir_scale=1.25, plots_dir=folder)[0])
        print("   REAL %-5s %s | time %.2f->%.2f soc %.2f->%.2f minV %.2f events %d F1 %.3f score %.2f %s" % (
            name, res["failure_reason"], res["orig_time_s"], res["sim_time_s"], res["orig_final_soc_pct"], res["final_soc_pct"], res["min_voltage_v"],
            res["chatter_events"], res["spatial_f1"], res["score_total"], res["score_breakdown"]), flush=True)
    shutil.rmtree(folder, ignore_errors=True)
