"""wf2_conform_hidnoise.py: control for the offset-noise gate finding: HID-family stints A and F1 (builders copied from
wf2_conform_hidpolicy.py) with bus-current noise SD 4 A, 20 draws each, ours, fastsim from the CSV. Original docstring:
wf2_conform_hidpolicy.py: the policy on the HID-family stitched stints (builders as in wf2_conform_hidreplay.py; A = round-1
unscaled stitch: soc0 77.917, counter from 1.113, raw HID steps).  (a) fastsim: k_pow, k_fast, row_mode, price at each lap start
for ours; (b) REAL evaluate_scenario (hidden entry) for ours and the row-0 variant (wf2_conform_variant.py) on A, F1, F0, F3."""
import os, glob, shutil, dataclasses, numpy as np, pandas as pd
import fastsim as fs, harness as h
HERE = os.path.dirname(os.path.abspath(__file__)); TMP = "/tmp/wf2_conform_hidnoise"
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

from multiprocessing import Pool
def work(args):
    tag, k = args
    a = {"A": (77.917, 1.113, None, False), "F1": (77.917, 1.113, None, True)}[tag]
    df = stitched(*a)
    folder = os.path.join(TMP, "%s_%d" % (tag, k)); os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "BC_Hacks_hidden_judging_stress_test.csv"); df.to_csv(path, index=False)
    s = fs.load_scenario(os.path.basename(path), ir_scale=1.25, data_dir=folder); shutil.rmtree(folder, ignore_errors=True)
    cur = np.asarray(s.a["bus_current_a"]) + np.random.default_rng(1000 + k).normal(0, 4.0, s.n); s.a["bus_current_a"] = cur; s.cur = cur.tolist()
    r = fs.score(s, track, fs.run(s, track, step_fn=h.fresh().step))
    return tag, k, r["total"], ",".join(r["fails"]) or "PASS", r["min_v"]
if __name__ == "__main__":
    with Pool(16) as pool:
        res = pool.map(work, [(t, k) for t in ("A", "F1") for k in range(20)])
    for t in ("A", "F1"):
        q = [r for r in res if r[0] == t]
        print("%s noise 4 A, 20 draws: fails %d, min V lowest %.2f median %.2f, mean total %.2f" % (t, sum(1 for r in q if r[3] != "PASS"), min(r[4] for r in q), float(np.median([r[4] for r in q])), float(np.mean([r[2] for r in q]))))
