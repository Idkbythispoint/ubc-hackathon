"""wf2_vcrash_hidseq: live-HID procedure on ONE loaded module (pre-flight hid_test_1, then another HID lap),
hid_playback.py metrics for the second file: carried state (team_submission.py, wf_crash_variant.py) vs
fresh module vs wf_crash_variant_all.py (clock-reset)."""
import os, glob
import numpy as np
import fastsim as fs
HERE = os.path.dirname(os.path.abspath(__file__))
KEYS = ["time_s", "lap", "lap_distance_m", "total_distance_m", "speed_kmh", "throttle_pct", "brake_pct",
        "bus_voltage_v", "bus_current_a", "soc_pct", "cum_energy_kwh", "g_lat", "g_long"]
off = fs.official(); track = fs.load_track()
files = sorted(glob.glob(os.path.join(os.path.dirname(HERE), "Data for HID opperation", "*.csv")))
def play(step, f):
    d = off.load_clean_csv(f); cues = []; rs = []
    for _, row in d.iterrows():
        ti = int(np.clip(round(row["lap_distance_m"]), 0, track.n - 1))
        tel = {k: (int(row[k]) if k == "lap" else float(row[k])) for k in KEYS}
        o = step(tel, track.ctx[ti]); cues.append(o["lift_cue"]); rs.append(o["cue_reason"])
    cues = np.array(cues); brk = d.brake_pct.values
    rad = np.array([track.radius[int(np.clip(round(x), 0, track.n - 1))] for x in d.lap_distance_m])
    dnb = np.array([track.dnb[int(np.clip(round(x), 0, track.n - 1))] for x in d.lap_distance_m])
    win = (dnb >= 10) & (dnb <= 85) & (brk == 0)
    on = np.where(np.diff(np.r_[0, cues]) == 1)[0]; offi = np.where(np.diff(np.r_[cues, 0]) == -1)[0]
    tp = int((cues & win).sum()); fp = int((cues & ~win).sum()); fn = int((~cues.astype(bool) & win).sum())
    f1 = 2 * tp / max(1, 2 * tp + fp + fn)
    return (f"cue {100*cues.mean():.1f}% pulses {len(on)} shortest {min(offi-on+1) if len(on) else 0} | brake>0 {int((cues & (brk > 0)).sum())} "
            f"radius<40 {int((cues & (rad < 40)).sum())} | window F1 {f1:.3f} (tp {tp} fp {fp} fn {fn}) | derate {rs.count('derate')} limp {rs.count('limp')} row {rs.count('row')}"), cues
for second in files[1:]:
    print("== pre-flight", os.path.basename(files[0]), "then", os.path.basename(second))
    for label, v, carry in (("fresh module (reference)", "team_submission.py", False), ("team_submission carried", "team_submission.py", True),
                            ("wf_crash_variant carried", "wf_crash_variant.py", True), ("wf_crash_variant_all carried", "wf_crash_variant_all.py", True)):
        step = off.load_team_strategy(os.path.join(HERE, v))
        if carry:
            play(step, files[0])
        s, c = play(step, second)
        if not carry: ref = c
        print("   %-30s %s | rows differing from fresh %d" % (label, s, int((c != ref).sum())))
