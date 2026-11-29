"""wf2_conform_cmp.py <seed0> <n_per_case> [pool]: fastsim vs the REAL test.py on generated stints written to CSV the way
final_check.py / official_suite.py do (time_s, the 12 columns, stint_phase = PHASE4_NOISY_HIGH_IR where gen's IR multiplier
> 1.1 else PHASE1_BASE).  Every stint is scored in these file variants:
  phase   : CSV with the stint_phase column (scorer's composite branch, per-row R)
  nophase : same CSV without stint_phase (scorer uses the hidden entry's ir_scale 1.25 on every row)
  offset  : phase CSV, but soc_pct[0] = 77.917 and the counter shifted by +1.113 kWh (HID lap-1 start values)
  nan     : phase CSV with 2 % NaN cells in each of bus_current_a, dc_power_kw, cum_energy_kwh, throttle_pct, brake_pct, g_lat
            (only on every 4th stint)
Real path: CSV -> test.load_clean_csv -> test.evaluate_scenario('hidden_stress_22lap', ir_scale=1.25); plotting is replaced by a
capture of traces and stats (it only draws). Fast paths: (G) the gen.Scenario object itself, as all validation scripts use it
(only comparable to the phase variant), (C) fastsim.load_scenario on the same CSV with ir_scale 1.25.
For never-cue and team_submission.py: every stat, every score component, scorer's total, cue sequence and traces."""
import os, sys, shutil, json, numpy as np, pandas as pd
from multiprocessing import Pool
import fastsim as fs, gen, harness as h

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = "/tmp/wf2_conform_tmp"
CASES = [("single", None), ("single", None), ("composite", None), ("composite", None), ("endgame", None), ("endgame", None),
         ("endgame", "extreme"), ("composite", "noise")]
KEYS = ["time", "soc", "minv", "maxp", "events", "f1raw", "pace", "energy", "chatter", "f1", "total"]


def build(seed, kind, mod, track):
    gen.ENDGAME_RANGE = (5.30, 5.60) if mod == "extreme" else (5.05, 5.30)
    sc = gen.random_scenario(np.random.default_rng(seed), track, kind=kind, idx=seed)
    gen.ENDGAME_RANGE = (5.05, 5.30)
    if mod == "noise":
        nrng = np.random.default_rng(seed + 7)
        sc.a["bus_current_a"] = np.asarray(sc.a["bus_current_a"]) + nrng.normal(0, 4.0, sc.n)
        sc.cur = sc.a["bus_current_a"].tolist()
    return sc


def parts(st, base):
    dt = st["norm_time_s"] - base["norm_time_s"]
    pace = 45.0 * float(np.clip(1.0 - max(0.0, dt - 3.0) / 30.0, 0, 1))
    b = base["norm_final_soc"]; m = st["norm_final_soc"]
    eff = max(max(0.0, m - b), m if b >= 25.0 else 0.0); en = 25.0 * float(np.clip(min(25.0, eff) / 25.0, 0, 1))
    ch = 8.0 * float(np.clip(1.0 - st["chatter_events"] / max(25.0, st["logged_laps"] * 8.0), 0, 1)); f1 = 7.0 * st["spatial_f1"]
    return dict(time=st["norm_time_s"], soc=m, minv=st["min_v"], maxp=st["max_p_kw"], events=st["chatter_events"],
                f1raw=st["spatial_f1"], pace=pace, energy=en, chatter=ch, f1=f1)


def fast_gate(st):
    f = []
    if st["norm_final_soc"] < 2.0: f.append("soc")
    if st["min_v"] < 392.0: f.append("volt")
    if st["max_p_kw"] > 75.1: f.append("power")
    return f


def work(args):
    k, seed = args
    kind, mod = CASES[k % len(CASES)]
    off = fs.official(); cap = {}

    def grab(name, ot, mt, os_, ms, pdir):
        cap.update(ot=ot, mt=mt, os=os_, ms=ms); return ""
    off.plot_scenario_comparison = grab
    track = fs.load_track()
    sc = build(seed, kind, mod, track)
    folder = os.path.join(TMP, "c%d" % seed); os.makedirs(folder, exist_ok=True)
    base_df = pd.DataFrame({c: sc.a[c] for c in fs.Scenario.COLS}); base_df.insert(0, "time_s", np.arange(sc.n) * 0.1)
    variants = {}
    d = base_df.copy(); d["stint_phase"] = np.where(sc.phase_ir > 1.1, "PHASE4_NOISY_HIGH_IR", "PHASE1_BASE"); variants["phase"] = d
    variants["nophase"] = base_df.copy()
    d = variants["phase"].copy(); d.loc[0, "soc_pct"] = 77.917; d["cum_energy_kwh"] = d["cum_energy_kwh"] + 1.113; variants["offset"] = d
    if k % 4 == 0:
        d = variants["phase"].copy(); rng = np.random.default_rng(seed + 99)
        for c in ("bus_current_a", "dc_power_kw", "cum_energy_kwh", "throttle_pct", "brake_pct", "g_lat"):
            idx = rng.choice(np.arange(1, sc.n), size=int(0.02 * sc.n), replace=False); d.loc[idx, c] = np.nan
        variants["nan"] = d
    tdf = off.load_clean_csv(os.path.join(fs.DATA, "track.csv"))
    out = {"seed": seed, "kind": sc.kind + ("/" + mod if mod else ""), "rows": sc.n, "ir125_rows": int((sc.phase_ir > 1.1).sum()), "var": {}}
    for vname, vdf in variants.items():
        path = os.path.join(folder, "BC_Hacks_hidden_judging_stress_test.csv"); vdf.to_csv(path, index=False)
        odf = off.load_clean_csv(path)
        fsc = fs.load_scenario(os.path.basename(path), ir_scale=1.25, data_dir=folder)
        vo = {"rows_csv": len(odf), "rint_rows_0625_C": int(np.sum(np.isclose(fsc.rint, 0.625)))}
        for pol in ("never", "ours"):
            step = (lambda t, k_: {"lift_cue": 0}) if pol == "never" else off.load_team_strategy(os.path.join(HERE, "team_submission.py"))
            res, _ = off.evaluate_scenario("hidden_stress_22lap", odf, tdf, step, ir_scale=1.25, plots_dir=folder)
            real = parts(cap["ms"], cap["os"]); real["total"] = res.score_total; real["gate"] = res.failure_reason
            mt = cap["mt"]
            paths = {"C": fsc}
            if vname == "phase": paths["G"] = sc
            po = {"real": real}
            for pn, s_ in paths.items():
                fb = fs.run(s_, track, cues=[0] * s_.n, record=True)
                st = fb if pol == "never" else fs.run(s_, track, step_fn=h.fresh().step, record=True)
                fr = fs.score(s_, track, st, base=fb)
                fast = parts(st, fb); fast["total"] = fr["total"]; fast["gate"] = ",".join(fr["fails"]) or "PASS"
                rec = st["rec"]
                with np.errstate(invalid="ignore"):
                    po[pn] = {"fast": fast,
                              "cue_mismatch_rows": int(np.sum(mt["lift_cue"].values != rec["cue"].astype(int))),
                              "max_abs_soc_trace": float(np.nanmax(np.abs(mt["soc_pct"].values - rec["soc"]))) if np.isfinite(rec["soc"]).any() else float("nan"),
                              "nan_soc_rows": int(np.sum(~np.isfinite(rec["soc"]))),
                              "max_abs_volt_trace": float(np.nanmax(np.abs(mt["bus_voltage_v"].values - rec["volt"]))) if np.isfinite(rec["volt"]).any() else float("nan"),
                              "max_abs_time_trace": float(np.nanmax(np.abs(mt["time_s"].values - rec["time"])))}
            vo[pol] = po
        out["var"][vname] = vo
    shutil.rmtree(folder, ignore_errors=True)
    return out


if __name__ == "__main__":
    s0 = int(sys.argv[1]); per = int(sys.argv[2]); npool = int(sys.argv[3]) if len(sys.argv) > 3 else 16
    jobs = [(k, s0 + k) for k in range(per * len(CASES))]
    with Pool(npool) as pool:
        res = pool.map(work, jobs, chunksize=1)
    json.dump(res, open("wf2_conform_cmp_%d.json" % s0, "w"), default=float)
    for vname in ("phase", "nophase", "offset", "nan"):
        for pn in ("G", "C"):
            worst = {k: 0.0 for k in KEYS}; worst_tr = {}; n = 0; gate_dis = []; tot_dis = []
            for r in res:
                if vname not in r["var"]: continue
                v = r["var"][vname]
                for pol in ("never", "ours"):
                    if pn not in v[pol]: continue
                    n += 1
                    R, F = v[pol]["real"], v[pol][pn]["fast"]
                    for k in KEYS:
                        dv = abs(R[k] - F[k]); worst[k] = max(worst[k], dv if dv == dv else float("inf"))
                    for k in ("cue_mismatch_rows", "max_abs_soc_trace", "max_abs_volt_trace", "max_abs_time_trace", "nan_soc_rows"):
                        x = v[pol][pn][k]; worst_tr[k] = max(worst_tr.get(k, 0), x if x == x else float("inf"))
                    if (R["gate"] == "PASS") != (F["gate"] == "PASS"): gate_dis.append((r["seed"], pol, R["gate"], F["gate"]))
                    if abs(R["total"] - F["total"]) > 0.0051: tot_dis.append((r["seed"], pol, R["total"], round(F["total"], 3)))
            if n == 0: continue
            print("VARIANT %-8s path %s  (n %d stint-policy pairs)" % (vname, pn, n))
            print("   max |real - fast|:", json.dumps({k: float("%.3g" % v) for k, v in worst.items()}))
            print("   trace:", json.dumps({k: float("%.3g" % v) for k, v in worst_tr.items()}))
            print("   gate disagreements %d %s | total disagreements >0.005: %d %s" % (len(gate_dis), gate_dis[:6], len(tot_dis), tot_dis[:6]))
    print("\nper stint (real totals): seed kind | phase never/ours | nophase never/ours | offset never/ours")
    for r in res:
        V = r["var"]
        print("  %d %-20s ir125 %5d | %s" % (r["seed"], r["kind"], r["ir125_rows"], " | ".join(
            "%s %s %.2f/%s %.2f" % (vn, V[vn]["never"]["real"]["gate"][:4], V[vn]["never"]["real"]["total"], V[vn]["ours"]["real"]["gate"][:4], V[vn]["ours"]["real"]["total"])
            for vn in ("phase", "nophase", "offset", "nan") if vn in V)))
