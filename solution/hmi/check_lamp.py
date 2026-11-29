"""check_lamp.py [csv ...] [--total-laps N] - headless check of what the driver display would show.

For each file: lamp pulses and the shortest, frames lit while braking or in a tight corner (must be 0),
what happens on each braking-zone approach (lit or not, lead time before the brake), warning changes.
Exit code 1 if a display rule is broken."""
import glob, os, sys
import hmi_core as hc


def runs(flags):
    out, start = [], None
    for i, f in enumerate(list(flags) + [0]):
        if f and start is None:
            start = i
        elif not f and start is not None:
            out.append((start, i - 1)); start = None
    return out


def check(path, total_laps=22, cfg=None, verbose=True):
    fr = list(hc.replay(path, total_laps=total_laps, cfg=cfg))
    n = len(fr)
    lamp = [f[4]["lamp"] for f in fr]; cue = [f[4]["cue"] for f in fr]
    brake = [f[1]["brake_pct"] > 0 for f in fr]; tight = [f[2]["corner_radius_m"] < 40.0 for f in fr]
    dist = [f[1]["lap_distance_m"] for f in fr]; dnb = [f[2]["dist_to_next_brake_m"] for f in fr]
    thr = [f[1]["throttle_pct"] for f in fr]
    pulses = runs(lamp); raw = runs(cue)
    bad_brake = sum(1 for a, b in zip(lamp, brake) if a and b); bad_tight = sum(1 for a, b in zip(lamp, tight) if a and b)
    start_shown = sum(1 for f in fr if f[4]["lamp"] and f[4]["reason"] == "start")
    lit_no_cue = sum(1 for f in fr if f[4]["lamp"] and not f[4]["cue"])
    leads = []
    for a, b in pulses:
        nb = next((i for i in range(b + 1, min(n, b + 30)) if brake[i]), None)
        leads.append(None if nb is None else round((nb - a) * 0.1, 1))
    gaps = [pulses[k + 1][0] - pulses[k][1] - 1 for k in range(len(pulses) - 1)]
    # approaches: the scorer's lift window, 10-85 m before a braking zone with the brake off
    win = [(10.0 <= d <= 85.0) and not b for d, b in zip(dnb, brake)]
    app = []
    for a, b in runs(win):
        lit = [i for i in range(a, b + 1) if lamp[i]]
        nb = next((i for i in range(b, n) if brake[i]), None)       # first brake frame at or after the window
        lead = None if (not lit or nb is None) else (nb - lit[0]) * 0.1
        app.append((round(dist[a]), round(dist[b]), b - a + 1, len(lit), sum(cue[a:b + 1]),
                    sum(1 for i in range(a, b + 1) if not tight[i]), lead, len(runs(lamp[a:b + 1]))))
    v_changes = sum(1 for i in range(1, n) if fr[i][4]["v_level"] != fr[i - 1][4]["v_level"])
    s_changes = sum(1 for i in range(1, n) if fr[i][4]["low_soc"] != fr[i - 1][4]["low_soc"])
    step_ms = [f[5] for f in fr]
    res = {"file": os.path.basename(path), "rows": n, "lamp_on": sum(lamp), "pulses": len(pulses),
           "shortest": min((b - a + 1 for a, b in pulses), default=0), "shortest_gap": min(gaps, default=0),
           "raw_on": sum(cue), "raw_pulses": len(raw), "bad_brake": bad_brake, "bad_tight": bad_tight,
           "start_shown": start_shown, "v_changes": v_changes, "soc_changes": s_changes,
           "v_level_end": fr[-1][4]["v_level"], "low_soc_end": fr[-1][4]["low_soc"],
           "step_ms_max": max(step_ms), "step_ms_mean": sum(step_ms) / n,
           "approaches": len(app), "approaches_lit": sum(1 for x in app if x[3] > 0),
           "approaches_split": sum(1 for x in app if x[7] > 1)}
    if verbose:
        print(f"{res['file']}: {n} frames | strategy cue on {res['raw_on']} frames in {res['raw_pulses']} pulses | "
              f"lamp on {res['lamp_on']} frames in {res['pulses']} pulses, shortest {res['shortest']} frames, shortest dark gap {res['shortest_gap']}")
        print(f"   lit while braking {bad_brake} | lit in tight corner {bad_tight} | first-row cue shown {start_shown} | "
              f"voltage warning changes {v_changes} (ends at level {res['v_level_end']}) | low-charge changes {s_changes} (ends {res['low_soc_end']}) | "
              f"step() mean {res['step_ms_mean']:.3f} ms, max {res['step_ms_max']:.2f} ms")
        print("   lamp pulses (lap m from, to, frames, seconds from lamp-on to brake):", [(round(dist[a]), round(dist[b]), b - a + 1, l) for (a, b), l in zip(pulses, leads)])
        print(f"   frames lit with the strategy cue off (bridged gaps / minimum on-time): {lit_no_cue}")
        print(f"   approaches lit {res['approaches_lit']} of {res['approaches']}, split into more than one flash {res['approaches_split']}")
        for x in (app if "--approaches" in sys.argv else []):
            print(f"      {x[0]:4d}-{x[1]:4d} m: {x[2]:3d} frames, usable (radius >= 40) {x[5]:3d}, strategy cue {x[4]:3d}, lamp {x[3]:3d} in {x[7]} flash(es), "
                  f"lead before brake {'-' if x[6] is None else '%.1f s' % x[6]}")
    return res


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    tl = 22
    if "--total-laps" in sys.argv:
        tl = int(sys.argv[sys.argv.index("--total-laps") + 1]); args = [a for a in args if a != str(tl)]
    files = args or sorted(glob.glob(os.path.join(hc.ROOT, "Data for HID opperation", "*.csv")))
    bad = 0
    for f in files:
        r = check(f, tl)
        bad += r["bad_brake"] + r["bad_tight"] + r["start_shown"]
    print("RULES OK" if bad == 0 else f"RULES BROKEN: {bad} frames")
    sys.exit(1 if bad else 0)
