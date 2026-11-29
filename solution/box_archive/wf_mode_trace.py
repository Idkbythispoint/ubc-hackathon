"""wf_mode_trace.py <seed> '<json list of cfgs>': lap-by-lap trace (row_mode, lam_e, proj, gain %, dt s, events) per cfg."""
import sys, json, numpy as np
import fastsim as fs, gen, harness as h
track = fs.load_track()
seed = int(sys.argv[1]); cfgs = json.loads(sys.argv[2])
sc = gen.random_scenario(np.random.default_rng(seed), track, idx=seed)
print(seed, sc.kind, "".join(s[0] for s, _ in sc.plan), "power_scale %.3f" % sc.power_scale)
for cfg in cfgs:
    m = h.fresh(**cfg); p = m._POLICY; rows = []; last = [0]
    def stepf(tel, tr):
        o = m.step(tel, tr)
        if p.lap_idx != last[0]:
            last[0] = p.lap_idx
            rows.append("L%d %s%s pj%5.1f g%5.1f dt%5.2f ev%d pr%.2g" % (p.lap_idx, "R" if p.row_mode else "-", "E" if p.lam_e > 0.5 else "w", p.proj_b or 0, p.saved_kwh / 5.04 * 100, p.dt_lost, p.ev, p.row_price if p.row_mode else p.t1_price))
        return o
    st = fs.run(sc, track, step_fn=stepf); r = fs.score(sc, track, st)
    print(json.dumps(cfg), "tot %.2f pace %.2f en %.2f ch %.2f f1 %.2f dt %.2f gain %.2f base %.1f minV %.1f fails %s" % (r["total"], r["pace"], r["energy"], r["chatter"], r["f1"], r["dt"], r["soc"] - r["base_soc"], r["base_soc"], r["min_v"], r["fails"]))
    for i in range(0, len(rows), 4): print("   " + " | ".join(rows[i:i+4]))
