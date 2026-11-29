"""Replay the single-lap HID files through step() the way live judging feeds them, and report cue behaviour."""
import numpy as np, glob, os, sys
import harness as h, fastsim as fs
KEYS = ["time_s", "lap", "lap_distance_m", "total_distance_m", "speed_kmh", "throttle_pct", "brake_pct",
        "bus_voltage_v", "bus_current_a", "soc_pct", "cum_energy_kwh", "g_lat", "g_long"]
if __name__ == "__main__":
    track = fs.load_track()
    for f in sorted(glob.glob("../Data for HID opperation/*.csv")):
        d = fs.official().load_clean_csv(f); m = h.fresh(); cues = []; reasons = []
        for _, row in d.iterrows():
            ti = int(np.clip(round(row["lap_distance_m"]), 0, track.n - 1))
            tel = {k: (int(row[k]) if k == "lap" else float(row[k])) for k in KEYS}
            o = m.step(tel, track.ctx[ti]); cues.append(o["lift_cue"]); reasons.append(o["cue_reason"])
        cues = np.array(cues); brk = d.brake_pct.values
        rad = np.array([track.radius[int(np.clip(round(x), 0, track.n - 1))] for x in d.lap_distance_m])
        on = np.where(np.diff(np.r_[0, cues]) == 1)[0]; off = np.where(np.diff(np.r_[cues, 0]) == -1)[0]
        print(f"{os.path.basename(f)}: cue on {100*cues.mean():.1f}% of rows, {len(on)} pulses, shortest {min(off-on+1) if len(on) else 0} rows | "
              f"cue while brake>0: {int((cues & (brk > 0)).sum())} | cue with radius<40: {int((cues & (rad < 40)).sum())} | derate rows {reasons.count('derate')} | price {m._POLICY.price:.2f}")
        print("   pulses (lap m):", [(round(d.lap_distance_m[a]), round(d.lap_distance_m[b])) for a, b in zip(on, off)])
