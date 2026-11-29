"""wf2_conform_feasoff.py <seed0> <n>: physically consistent stints that do not start at 100 % with a zero counter (the HID family's
lap 1 starts at soc 77.917 % with cum_energy_kwh 1.113 kWh). Each generated stint (normal gen mix) has its current, power and
energy steps scaled so the LOGGED stint goes 77.917 % -> e_end %, e_end ~ U(2, 12); soc_pct[0] = 77.917. Two families:
  off   : counter starts at 1.113 kWh (test.py books it on row 0 unless that row is cued with throttle > 5 or braking)
  nooff : counter starts at 0
fastsim from the Scenario (fastsim equals test.py on such files: wf2_conform_cmp 'offset' variant, 96 pairs, max diff 0.005).
Policies: never-cue, team_submission.py ('ours'), wf2_conform_variant.py ('row0': cue forced on row 0 if throttle > 5)."""
import os, sys, json, numpy as np, pandas as pd
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
HERE = os.path.dirname(os.path.abspath(__file__))
_track = None
def make(seed, fam):
    sc = gen.random_scenario(np.random.default_rng(seed), _track, idx=seed)
    e_end = float(np.random.default_rng(seed + 5).uniform(2.0, 12.0))
    dE = np.asarray(sc.dE); f = ((77.917 - e_end) / 100 * 5.04) / dE.sum()
    cols = {c: np.asarray(sc.a[c], dtype=float).copy() for c in fs.Scenario.COLS}
    cols["bus_current_a"] *= f; cols["dc_power_kw"] *= f
    ce0 = 1.113 if fam == "off" else 0.0
    cols["cum_energy_kwh"] = ce0 + np.cumsum(dE * f)
    cols["soc_pct"] = 77.917 - (cols["cum_energy_kwh"] - ce0) / 5.04 * 100
    s = fs.Scenario(cols=cols, name="%s_%d" % (fam, seed), phase_ir=sc.phase_ir)
    s.kind = sc.kind
    return s, e_end, f
def work(args):
    global _track
    seed, fam = args
    if _track is None: _track = fs.load_track()
    s, e_end, f = make(seed, fam)
    base = fs.baseline(s, _track); bs = fs.score(s, _track, base, base=base)
    out = {"seed": seed, "fam": fam, "kind": s.kind, "e_end": e_end, "f": f, "never": (bs["total"], ",".join(bs["fails"]), bs["min_v"], bs["soc"])}
    for name, path in (("ours", os.path.join(HERE, os.environ["V7_OURS"]) if os.environ.get("V7_OURS") else None), ("row0", os.path.join(HERE, "cand_v7.py"))):
        m = h.fresh(path=path)
        r = fs.score(s, _track, fs.run(s, _track, step_fn=m.step), base=base)
        out[name] = (r["total"], ",".join(r["fails"]), r["min_v"], r["soc"], r["pace"], r["energy"], bool(m._POLICY.row_mode))
    return out
if __name__ == "__main__":
    s0, n = int(sys.argv[1]), int(sys.argv[2])
    with Pool(16) as pool:
        res = pool.map(work, [(s, fam) for s in range(s0, s0 + n) for fam in ("off", "nooff")], chunksize=4)
    json.dump(res, open("v7_feasoff_%d_%d.json" % (s0, n), "w"))
    for fam in ("off", "nooff"):
        rr = [r for r in res if r["fam"] == fam]
        nv = np.array([r["never"][0] for r in rr]); a = np.array([r["ours"][0] for r in rr]); b = np.array([r["row0"][0] for r in rr]); d = b - a
        print("%-6s n %d | never mean %.2f fails %d | ours mean %.2f fails %d lowest V %.1f lowest SoC %.2f mean pace %.2f energy %.2f | row0 mean %.2f fails %d lowest V %.1f lowest SoC %.2f | row0-ours %+.3f +- %.3f" % (
            fam, len(rr), nv.mean(), sum(1 for r in rr if r["never"][1]), a.mean(), sum(1 for r in rr if r["ours"][1]), min(r["ours"][2] for r in rr),
            min(r["ours"][3] for r in rr), np.mean([r["ours"][4] for r in rr]), np.mean([r["ours"][5] for r in rr]),
            b.mean(), sum(1 for r in rr if r["row0"][1]), min(r["row0"][2] for r in rr), min(r["row0"][3] for r in rr), d.mean(), d.std(ddof=1) / len(d) ** 0.5))
        bad = [(r["seed"], r["kind"], round(r["e_end"], 2), r["ours"][1], round(r["ours"][2], 1)) for r in rr if r["ours"][1]]
        if bad: print("   ours FAILS:", bad[:20])
        bad = [(r["seed"], r["kind"], round(r["e_end"], 2), r["row0"][1], round(r["row0"][2], 1)) for r in rr if r["row0"][1]]
        if bad: print("   row0 FAILS:", bad[:20])
        for k in ("single", "composite", "endgame"):
            q = [r for r in rr if r["kind"] == k]
            if q: print("   %-9s n %3d never %.2f ours %.2f row0 %.2f | ours lowest V %.1f" % (k, len(q), np.mean([r["never"][0] for r in q]), np.mean([r["ours"][0] for r in q]), np.mean([r["row0"][0] for r in q]), min(r["ours"][2] for r in q)))
