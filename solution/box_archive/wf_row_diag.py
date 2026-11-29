"""wf_row_diag.py <seed> [kind] [cfg json]: per-lap log of one generated stint in row mode (price, gain, dt, derates)."""
import sys, json, numpy as np
import fastsim as fs, gen, harness as h
T = fs.load_track()
seed = int(sys.argv[1]); kind = sys.argv[2] if len(sys.argv) > 2 else None
cfg = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
sc = gen.random_scenario(np.random.default_rng(seed), T, kind=kind, idx=seed)
path = cfg.pop("path", None)
m = h.fresh(path=path, **cfg); P = m._POLICY
laps = []
def stepf(tel, trk):
    lap0 = P.lap
    out = m.step(tel, trk)
    if P.lap != lap0:
        laps.append(dict(lap=P.lap, row=P.row_mode, price=P.row_price, t1=P.t1_price, gain=P.saved_kwh / 5.04 * 100 * 22 / P.total_laps,
                         dt=P.dt_lost * 22 / P.total_laps, proj=P.proj_b, lam=P.lam_e, der=P.n_derate, gate=P.row_gate, corr=P.row_corr,
                         nrow=P.n_row, soc=tel["soc_pct"], e=(P.lap_hist[-1]["e"] if P.lap_hist else 0)))
    return out
st = fs.run(sc, T, step_fn=stepf, record=True)
r = fs.score(sc, T, st)
print(sc.kind, sc.plan[0], [p[0][:3] + ("*" if p[1] > 1 else "") for p in sc.plan])
print("total %.2f pace %.2f en %.2f f1 %.2f dt %.2f base %.2f soc %.2f minV %.1f" % (r["total"], r["pace"], r["energy"], r["f1"], r["dt"], r["base_soc"], r["soc"], r["min_v"]))
for d in laps:
    print("L%2d row %d lam %d price %5.2f t1 %5.2f gain %6.2f dt %5.2f proj %6.2f der %4d gate %d corr %.2f nrow %5d soc %5.1f e %.3f" % (
        d["lap"], d["row"], d["lam"], d["price"], d["t1"], d["gain"], d["dt"], d["proj"] if d["proj"] is not None else -99, d["der"], d["gate"], d["corr"], d["nrow"], d["soc"], d["e"]))
