"""wf_mode_entry.py <n> <seed0> [path]: value of entering row mode at a fixed lap.
For each generated stint: default policy, pulse-only (row_rule false), and "switch at lap k"
(row mode forced off before lap k and forced on from lap k) for k in K.  Also a per-lap trace
of the observables (from the pulse-only run: projection inputs) at each lap start.
Writes wf_mode_entry_<seed0>_<n>.json."""
import sys, json, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None
K = [1, 3, 5, 7, 9, 11, 13, 15, 17]


def parts(r):
    return dict(tot=r["total"], pace=r["pace"], en=r["energy"], ch=r["chatter"], f1=r["f1"], dt=r["dt"],
                soc=r["soc"], base=r["base_soc"], minv=r["min_v"], fail=bool(r["fails"]), ev=r["events"])


def run_switch(sc, base_cfg, k, trace=False):
    m = h.fresh(**base_cfg)
    p = m._POLICY
    laps = []
    last = [0]
    entry = [None]

    def stepf(tel, tr):
        if k is not None:
            L = int(tel.get("lap", 1))
            m.CONFIG["row_force"] = (L >= k)
            if L >= k and not p.row_mode:
                p.row_mode = True
        out = m.step(tel, tr)
        if p.row_mode and entry[0] is None:
            entry[0] = p.lap_idx
        if trace and p.lap_idx != last[0]:
            last[0] = p.lap_idx
            hh = p.lap_hist
            laps.append(dict(L=p.lap_idx, proj=p.proj_b, e=[x["e"] for x in hh], soc=p.soc_now,
                             lam=p.lam_e, dt=p.dt_lost, gain=p.saved_kwh / 5.04 * 100.0, row=bool(p.row_mode),
                             r=p.r_est))
        return out
    st = fs.run(sc, _track, step_fn=stepf)
    r = fs.score(sc, _track, st)
    return parts(r), laps, entry[0]


def work(args):
    global _track
    seed, path = args
    if _track is None:
        _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, idx=seed)
    base = {"path": path} if path else {}
    d, dl, de = run_switch(sc, dict(base), None, trace=True)
    pu, pl, _ = run_switch(sc, dict(base, row_rule=False), None, trace=True)
    sw = {}
    for k in K:
        sw[k], _, _ = run_switch(sc, dict(base), k)
    return dict(seed=seed, kind=sc.kind, plan=[s for s, _ in sc.plan], irm=[i for _, i in sc.plan],
                scale=sc.power_scale, d=d, p=pu, sw=sw, entry=de, dlaps=dl, plaps=pl)


if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2]); path = sys.argv[3] if len(sys.argv) > 3 else None
    with Pool(8) as pool:
        res = pool.map(work, [(s, path) for s in range(s0, s0 + n)], chunksize=1)
    json.dump(res, open("wf_verify_mode0_entry_%d_%d.json" % (s0, n), "w"))
    D = np.array([r["d"]["tot"] for r in res]); P = np.array([r["p"]["tot"] for r in res])
    S = np.array([[r["sw"][k]["tot"] for k in K] for r in res])
    print("n %d  default %.3f  pulse %.3f  " % (n, D.mean(), P.mean()) +
          "  ".join("k%d %.3f" % (k, S[:, i].mean()) for i, k in enumerate(K)))
    best = np.maximum(P, S.max(axis=1))
    print("oracle best of pulse/switch-k %.3f (regret of default %.3f)" % (best.mean(), (best - D).mean()))
    print("fails: default %d pulse %d switch %d" % (sum(r["d"]["fail"] for r in res), sum(r["p"]["fail"] for r in res),
                                                     sum(r["sw"][k]["fail"] for r in res for k in K)))
