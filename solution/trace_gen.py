"""trace_gen.py <seed> [cfg json]: per-lap trace of the policy on one generated stint."""
import sys, json, numpy as np
import fastsim as fs, gen, harness
track = fs.load_track()
seed = int(sys.argv[1]); cfg = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
sc = gen.random_scenario(np.random.default_rng(seed), track, idx=seed)
pol = harness.fresh(**cfg); pp = pol._POLICY
rows = {}
def step(tel, trk):
    o = pol.step(tel, trk)
    rows[tel["lap"]] = (pp.row_mode, pp.row_price, pp.t1_price, pp.lam_e, pp.saved_kwh / 5.04 * 100, pp.dt_lost, pp.proj_b or 0, pp.ev, pp.row_w, pp.row_corr, pp.n_derate, tel["soc_pct"], pp.mem_miss, pp.ref_err)
    return o
st = fs.run(sc, track, step_fn=step); r = fs.score(sc, track, st)
print(sc.kind, getattr(sc, "desc", ""), "total %.2f pace %.1f en %.1f ch %.1f f1 %.2f dt %+.2f gain %.2f base %.1f ev %d" % (r["total"], r["pace"], r["energy"], r["chatter"], r["f1"], r["dt"], r["soc"] - r["base_soc"], r["base_soc"], r["events"]), r["fails"])
lap = np.asarray(sc.lap); dE = np.asarray(sc.dE)
pg = pd = 0
for l in sorted(rows):
    m, rp, tp, lam, g, dt, pb, ev, w, corr, nd, soc, mm, re = rows[l]
    print("lap %2d rows %3d logE %.2f%% | row %d price %5.2f t1 %5.2f lamE %.0f w %4.1f corr %.2f | gain %5.2f (+%.2f) dt %5.2f (%+.2f) projb %6.1f ev %4d derate %3d soc %.1f miss %d err %.2f" % (
        l, (lap == l).sum(), dE[lap == l].sum() / 5.04 * 100, m, rp, tp, lam, w, corr, g, g - pg, dt, dt - pd, pb, ev, nd, soc, mm, re))
    pg, pd = g, dt
