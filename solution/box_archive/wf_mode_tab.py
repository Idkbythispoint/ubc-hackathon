"""wf_mode_tab.py <n> <seed0> [path]: per-stint mode decision table.
For each generated stint: default policy (entry lap, projection at entry, lam_e trace), the
pulse-only policy (row_rule false) and row mode forced from lap 1 (row_force true).
Writes wf_mode_tab_<seed0>_<n>.json and prints a table."""
import sys, json, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None


def run_one(sc, cfg, trace=False):
    m = h.fresh(**cfg)
    p = m._POLICY
    laps = []
    last = [0]

    def stepf(tel, tr):
        out = m.step(tel, tr)
        if trace and p.lap_idx != last[0]:
            last[0] = p.lap_idx
            laps.append((p.lap_idx, bool(p.row_mode), p.proj_b, float(p.lam_e), p.saved_kwh / 5.04 * 100.0,
                         p.dt_lost, p.ev))
        return out
    st = fs.run(sc, _track, step_fn=stepf)
    r = fs.score(sc, _track, st)
    return r, laps, p


def work(args):
    global _track
    seed, path = args
    if _track is None:
        _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, idx=seed)
    base = {"path": path} if path else {}
    rd, laps, p = run_one(sc, dict(base), trace=True)
    rp, _, _ = run_one(sc, dict(base, row_rule=False))
    rf, _, _ = run_one(sc, dict(base, row_force=True))
    entry = next((L for (L, rm, *_r) in laps if rm), None)
    pe = next((pj for (L, rm, pj, *_r) in laps if rm), None)
    plan = [s for s, _ in sc.plan]
    def parts(r):
        return dict(tot=r["total"], pace=r["pace"], en=r["energy"], ch=r["chatter"], f1=r["f1"], dt=r["dt"],
                    soc=r["soc"], base=r["base_soc"], minv=r["min_v"], fail=bool(r["fails"]), ev=r["events"])
    return dict(seed=seed, kind=sc.kind, plan=plan, d=parts(rd), p=parts(rp), f=parts(rf), entry=entry,
                proj_entry=pe, final_row=bool(p.row_mode), final_lam=float(p.lam_e),
                laps=[(L, rm, None if pj is None else round(pj, 2), lam, round(g, 2), round(dt, 2), ev)
                      for (L, rm, pj, lam, g, dt, ev) in laps])


if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2]); path = sys.argv[3] if len(sys.argv) > 3 else None
    with Pool(8) as pool:
        res = pool.map(work, [(s, path) for s in range(s0, s0 + n)], chunksize=1)
    json.dump(res, open("wf_mode_tab_%d_%d.json" % (s0, n), "w"))
    res.sort(key=lambda r: r["d"]["base"])
    for r in res:
        d, p, f = r["d"], r["p"], r["f"]
        print("%d %-9s base %5.1f entry %4s projE %6s | def %5.2f pulse %5.2f force %5.2f | best-def %+5.2f %s" % (
            r["seed"], r["kind"], d["base"], r["entry"], "-" if r["proj_entry"] is None else "%.1f" % r["proj_entry"],
            d["tot"], p["tot"], f["tot"], max(p["tot"], f["tot"]) - d["tot"],
            "".join(s[0] for s in r["plan"])))
    D = np.array([r["d"]["tot"] for r in res]); P = np.array([r["p"]["tot"] for r in res]); F = np.array([r["f"]["tot"] for r in res])
    print("mean def %.2f pulse %.2f force %.2f best-of-3 %.2f" % (D.mean(), P.mean(), F.mean(), np.maximum(D, np.maximum(P, F)).mean()))
