"""wf2_conform_hidpolicy.py: the policy on the HID-family stitched stints (builders as in wf2_conform_hidreplay.py; A = round-1
unscaled stitch: soc0 77.917, counter from 1.113, raw HID steps).  (a) fastsim: k_pow, k_fast, row_mode, price at each lap start
for ours; (b) REAL evaluate_scenario (hidden entry) for ours and the row-0 variant (wf2_conform_variant.py) on A, F1, F0, F3."""
import os, glob, shutil, dataclasses, numpy as np, pandas as pd
import fastsim as fs, harness as h
HERE = os.path.dirname(os.path.abspath(__file__)); TMP = "/tmp/v8_hidpol"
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

import harness as h, fastsim as fs
df = stitched(77.917, 1.113, None, False)
folder = "/tmp/v8dbg"; os.makedirs(folder, exist_ok=True)
path = os.path.join(folder, "BC_Hacks_hidden_judging_stress_test.csv"); df.to_csv(path, index=False)
fsc = fs.load_scenario(os.path.basename(path), ir_scale=1.25, data_dir=folder)
for nm in ("cand_v7.py", "cand_v8.py"):
    m = h.fresh(path=os.path.join(HERE, nm)); snap = {}; last = [0]
    def step(t, k):
        o = m.step(t, k); P = m._POLICY
        if t["lap"] != last[0]:
            last[0] = t["lap"]; snap[t["lap"]] = (round(getattr(P, "g0", -1), 2), P.lam_e, int(P.row_mode), round(getattr(P, "proj_b", 0) or 0, 1), round(P.saved_kwh / 5.04 * 100, 2), round(t["soc_pct"], 1))
        return o
    st = fs.run(fsc, track, step_fn=step); r = fs.score(fsc, track, st)
    print(nm, round(r["total"], 2), "g0/lam_e/row/proj/saved%/soc at lap starts:", {L: snap[L] for L in (1, 2, 3, 5, 8, 12, 16, 20, 22) if L in snap})
