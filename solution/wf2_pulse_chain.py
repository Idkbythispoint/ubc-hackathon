"""wf2_pulse_chain.py <path>: stitch_test.py and hid_playback.py for the shipped file and for <path>, side by side
(same logic as those two scripts, which only know team_submission.py)."""
import sys, glob, os, numpy as np
import fastsim as fs, harness as h
track = fs.load_track(); pub = fs.load_public()
PATHS = (("ship", None), ("cand", sys.argv[1]))
def stitch(a, b, lap_cut=11):
    A, B = pub[a], pub[b]
    ia = np.where(A.a["lap"] <= lap_cut)[0]; ib = np.where(B.a["lap"] > lap_cut)[0]
    cols = {c: np.concatenate([A.a[c][ia], B.a[c][ib]]) for c in fs.Scenario.COLS}
    cols["soc_pct"][:] = 100.0
    return fs.Scenario(cols=cols, name="ds%d+ds%d" % (a + 1, b + 1), ir_scale=max(A.ir_scale, B.ir_scale))
print("== stitched public pairs")
for a, b in ((1, 0), (0, 4), (2, 4), (4, 0), (3, 0), (1, 4)):
    sc = stitch(a, b)
    base = fs.baseline(sc, track)
    line = "%-8s no-cue finish %.1f %% |" % (sc.name, base["norm_final_soc"])
    for label, path in PATHS:
        r = h.run(sc, track, path=path)
        line += " %s: %s soc %.2f minV %.1f ev %d score %.2f |" % (label, "FAIL" + str(r["fails"]) if r["fails"] else "ok", r["soc"], r["min_v"], r["events"], r["total"])
    print(line, flush=True)
print("== HID playback")
KEYS = ["time_s", "lap", "lap_distance_m", "total_distance_m", "speed_kmh", "throttle_pct", "brake_pct",
        "bus_voltage_v", "bus_current_a", "soc_pct", "cum_energy_kwh", "g_lat", "g_long"]
for f in sorted(glob.glob("../Data for HID opperation/*.csv")):
    d = fs.official().load_clean_csv(f)
    for label, path in PATHS:
        m = h.fresh(path=path); cues = []; reasons = []
        for _, row in d.iterrows():
            ti = int(np.clip(round(row["lap_distance_m"]), 0, track.n - 1))
            tel = {k: (int(row[k]) if k == "lap" else float(row[k])) for k in KEYS}
            o = m.step(tel, track.ctx[ti]); cues.append(o["lift_cue"]); reasons.append(o["cue_reason"])
        cues = np.array(cues); brk = d.brake_pct.values
        on = np.where(np.diff(np.r_[0, cues]) == 1)[0]; off = np.where(np.diff(np.r_[cues, 0]) == -1)[0]
        print(f"{label} {os.path.basename(f)}: cue on {100*cues.mean():.1f}% of rows, {len(on)} pulses, shortest {min(off-on+1) if len(on) else 0} rows | "
              f"cue while brake>0: {int((cues & (brk > 0)).sum())} | derate rows {reasons.count('derate')}", flush=True)
