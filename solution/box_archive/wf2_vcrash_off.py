"""wf2_vcrash_off: identity through the official test.py code (load_clean_csv + load_team_strategy +
simulate_trace) for team_submission.py and the round-1 variants, on the 5 public files, on hidden-style
22-lap files with a stint_phase column (written like final_check.write_hidden, seeds from 432000), on
the 3 HID single-lap files; plus an hid_playback-style raw replay of the HID files (file time_s,
no total_laps), fresh module per file and the three files back to back on ONE module.
usage: wf2_vcrash_off.py <n_endgame> <n_composite>"""
import sys, os, shutil, glob, traceback
import numpy as np, pandas as pd
from multiprocessing import Pool
import fastsim as fs, gen

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "Data for Algorithm")
TMP = "/tmp/wf2_vcrash_hidden"
VARS = [None, "wf_crash_variant.py", "wf_crash_variant2.py", "wf_crash_variant4.py", "wf_crash_variant_all.py",
        "wf2_vcrash_instr.py"]
KEYS = ["time_s", "lap", "lap_distance_m", "total_distance_m", "speed_kmh", "throttle_pct", "brake_pct",
        "bus_voltage_v", "bus_current_a", "soc_pct", "cum_energy_kwh", "g_lat", "g_long"]


def path_of(v):
    return os.path.join(HERE, v or "team_submission.py")


def write_hidden(sc, folder):
    os.makedirs(folder, exist_ok=True)
    shutil.copy(os.path.join(DATA, "track.csv"), folder)
    d = {c: sc.a[c] for c in fs.Scenario.COLS}
    df = pd.DataFrame(d)
    df.insert(0, "time_s", np.arange(len(df)) * 0.1)
    df["stint_phase"] = np.where(sc.phase_ir > 1.1, "PHASE4_NOISY_HIGH_IR", "PHASE1_BASE")
    f = os.path.join(folder, "BC_Hacks_hidden_judging_stress_test.csv")
    df.to_csv(f, index=False)
    return f


def official_job(a):
    label, f, ir = a
    off = fs.official()
    track_df = off.load_clean_csv(os.path.join(DATA, "track.csv"))
    df = off.load_clean_csv(f)
    cues = {}
    out = {"label": label, "rows": len(df), "phase_col": "stint_phase" in df.columns}
    for v in VARS:
        step = off.load_team_strategy(path_of(v))
        try:
            tr, stt = off.simulate_trace(df, track_df, step, ir_scale=ir)
        except Exception as e:
            out[str(v)] = "EXC " + type(e).__name__
            continue
        cues[v] = tr["lift_cue"].values.astype(int)
        if v is None:
            out["minV"] = round(stt["min_v"], 1)
            out["final_soc"] = round(stt["norm_final_soc"], 2)
        if v == "wf2_vcrash_instr.py":
            out["stats"] = dict(step.__globals__["WF2STATS"])
    for v in VARS[1:]:
        if v in cues and None in cues:
            out[v] = int((cues[v] != cues[None]).sum())
    return out


def hid_raw(files, path, one_module):
    off = fs.official()
    track = fs.load_track()
    res = []
    step = off.load_team_strategy(path) if one_module else None
    for f in files:
        if not one_module:
            step = off.load_team_strategy(path)
        d = off.load_clean_csv(f)
        cues = []
        for _, row in d.iterrows():
            ti = int(np.clip(round(row["lap_distance_m"]), 0, track.n - 1))
            tel = {k: (int(row[k]) if k == "lap" else float(row[k])) for k in KEYS}
            cues.append(step(tel, track.ctx[ti])["lift_cue"])
        res.append(np.array(cues, dtype=int))
    stats = dict(step.__globals__["WF2STATS"]) if "WF2STATS" in step.__globals__ else None
    return res, stats


if __name__ == "__main__":
    n_end, n_comp = int(sys.argv[1]), int(sys.argv[2])
    track = fs.load_track()
    jobs = [(n, os.path.join(DATA, f), ir) for n, f, ir, _ in fs.official().PUBLIC_DATASETS]
    for f in sorted(glob.glob(os.path.join(ROOT, "Data for HID opperation", "*.csv"))):
        jobs.append(("HID_" + os.path.basename(f), f, 1.0))
    seeds = [(432000 + i, "endgame") for i in range(n_end)] + [(432500 + i, "composite") for i in range(n_comp)]
    for s, k in seeds:
        sc = gen.random_scenario(np.random.default_rng(s), track, kind=k, idx=s)
        if sc.phase_ir is None:
            sc.phase_ir = np.ones(sc.n)
        f = write_hidden(sc, os.path.join(TMP, str(s)))
        jobs.append((f"hidden_{sc.kind}_{s}", f, 1.25))
    with Pool(min(24, len(jobs))) as pool:
        res = pool.map(official_job, jobs, chunksize=1)
    tot = {v: 0 for v in VARS[1:]}
    for r in res:
        print(r)
        for v in VARS[1:]:
            tot[v] += r[v] if isinstance(r.get(v), int) else 10 ** 9
    print("\nSUMMARY official simulate_trace: files", len(res), "rows", sum(r["rows"] for r in res),
          "with stint_phase", sum(r["phase_col"] for r in res), "| differing cue rows per variant:", tot)
    st = [r["stats"] for r in res if "stats" in r]
    print("   instr: a_guard_needed", sum(s["a_guard_needed"] for s in st), "b_fire", sum(s["b_fire"] for s in st),
          "c_fire", sum(s["c_fire"] for s in st), "c_changes", sum(s["c_changes"] for s in st),
          "min ticks at change (lap_idx>1)", min(s["c_min_ticks"] for s in st), "b_min_dt", min(s["b_min_dt"] for s in st))
    # HID raw replay (hid_playback.py style)
    files = sorted(glob.glob(os.path.join(ROOT, "Data for HID opperation", "*.csv")))
    ref, _ = hid_raw(files, path_of(None), False)
    print("\nHID raw replay, fresh module per file: rows", [len(c) for c in ref], "cue-on rows (orig)", [int(c.sum()) for c in ref])
    for v in VARS[1:]:
        cc, stats = hid_raw(files, path_of(v), False)
        print("   %-24s differing rows per file %s  stats %s" % (v, [int((a != b).sum()) for a, b in zip(cc, ref)], stats))
    print("HID raw replay, the 3 files back to back on ONE module (reused-module harness):")
    for v in VARS:
        cc, stats = hid_raw(files, path_of(v), True)
        print("   %-24s differing rows vs fresh-per-file %s  stats %s" % (v or "team_submission.py", [int((a != b).sum()) for a, b in zip(cc, ref)],
                                                                         None if not stats else {k: stats[k] for k in ("b_fire", "c_fire", "c_changes")}))
