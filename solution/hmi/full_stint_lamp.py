"""full_stint_lamp.py - what the display lamp does over the five full public stints (strategy run through test.py's simulator)."""
import importlib.util, os, sys
import hmi_core as hc
spec = importlib.util.spec_from_file_location("official_test_hmi", os.path.join(hc.ROOT, "test.py")); T = importlib.util.module_from_spec(spec)
sys.modules["official_test_hmi"] = T; spec.loader.exec_module(T)
track_df = T.load_clean_csv(os.path.join(hc.ROOT, "Data for Algorithm", "track.csv")); track = hc.load_track()
cfg = eval(sys.argv[1]) if len(sys.argv) > 1 else None
for name, fn, ir, w in T.PUBLIC_DATASETS:
    df = T.load_clean_csv(os.path.join(hc.ROOT, "Data for Algorithm", fn))
    step = hc.fresh_step(); disp = hc.Display(cfg, track); rec = []
    def wrapped(tel, trk):
        out = step(tel, trk) or {}
        d = disp.update(tel, trk, out)
        rec.append((d["lamp"], d["cue"], d["reason"], tel["brake_pct"] > 0, trk["corner_radius_m"] < 40.0, int(tel["lap"])))
        return out
    T.simulate_trace(df, track_df, wrapped, ir_scale=ir)
    lamp = [r[0] for r in rec]; n = len(rec); laps = max(r[5] for r in rec)
    page = [1 if (r[1] and not r[3] and not r[4]) else 0 for r in rec]
    def pulses(a):
        out, run = [], 0
        for v in a + [0]:
            if v: run += 1
            elif run: out.append(run); run = 0
        return out
    pl, pp = pulses(lamp), pulses(page)
    reasons = {}
    for i in range(n):
        if lamp[i] and (i == 0 or not lamp[i - 1]): reasons[rec[i][2]] = reasons.get(rec[i][2], 0) + 1
    per_lap = [sum(1 for i in range(1, n) if lamp[i] and not lamp[i - 1] and rec[i][5] == L) for L in range(1, laps + 1)]
    print(f"{name}: page rule {len(pp)} flashes ({sum(1 for x in pp if x < 3)} under 0.3 s), lit {100*sum(page)/n:.1f} % | "
          f"filtered {len(pl)} flashes ({sum(1 for x in pl if x < 3)} under 0.3 s, shortest {min(pl) if pl else 0}, median {sorted(pl)[len(pl)//2] if pl else 0}, longest {max(pl) if pl else 0} frames), "
          f"lit {100*sum(lamp)/n:.1f} %, lit with cue off {sum(1 for r in rec if r[0] and not r[1])}, bad {sum(1 for r in rec if r[0] and (r[3] or r[4]))}, by reason {reasons}")
    print("    flashes per lap:", per_lap)
