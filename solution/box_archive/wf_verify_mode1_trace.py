"""wf_verify_mode1_trace.py <seed>: plan, per-lap row_mode / projections, and score parts for base vs fast15."""
import sys, numpy as np
import fastsim as fs, gen, harness as h
seed = int(sys.argv[1]); track = fs.load_track()
sc = gen.random_scenario(np.random.default_rng(seed), track, idx=seed)
print(sc.kind, "power_scale %.3f" % sc.power_scale)
runs = []
for k, p in enumerate(sc.plan): pass
print("plan:", [(i + 1, s, irm) for i, (s, irm) in enumerate(sc.plan) if i == 0 or sc.plan[i - 1] != (s, irm)])
for name, cfg in (("base", {}), ("fast15", {"path": "wf_mode_variant.py", "wf_fast_x": 15})):
    m = h.fresh(**cfg); P = m._POLICY
    lap_prev = None; rows = []
    def step(tel, trk, _m=m):
        global lap_prev
        out = _m.step(tel, trk)
        L = int(tel.get("lap", 0))
        if L != lap_prev:
            rows.append((L, _m._POLICY.row_mode, round(_m._POLICY.proj_b or 0, 1)))
            lap_prev = L
        return out
    r = fs.score(sc, track, fs.run(sc, track, step_fn=step))
    print(name, "total %.2f pace %.1f energy %.1f chatter %.2f f1 %.2f base_soc %.1f dt %.2f ev %d" % (r["total"], r["pace"], r["energy"], r["chatter"], r["f1"], r["base_soc"], r["dt"], r["events"]))
    print("   lap,row_mode,proj:", rows)
    print("   lap energy kWh:", [round(x["e"], 3) for x in P.lap_hist])
