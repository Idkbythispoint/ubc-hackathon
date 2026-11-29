"""wf2_vmode_dissect.py <seed> [<seed> ...]: plan and per-lap projections (two-lap proj, last-lap proj_l, lim) for base and f15."""
import sys, json, numpy as np
import fastsim as fs, gen, harness as h
track = fs.load_track()
for seed in map(int, sys.argv[1:]):
    sc = gen.random_scenario(np.random.default_rng(seed), track, idx=seed)
    b = fs.baseline(sc, track)
    print("seed %d kind %s power %.3f plan %s | never-cue %.2f" % (seed, sc.kind, sc.power_scale,
          " ".join("%s%s" % (p[0][:2], "*" if p[1] > 1 else "") for p in sc.plan), b["norm_final_soc"]))
    for name, cfg in (("base", {}), ("f15", {"path": "wf_mode_variant.py", "wf_fast_x": 15})):
        m = h.fresh(**cfg); P = m.Policy; orig = P._plan; rows = []
        def pl(self, tel, orig=orig, m=m, rows=rows):
            orig(self, tel)
            hh = self.lap_hist
            if hh:
                c = m.CONFIG; scale = 22.0 / self.total_laps; pack = m.PACK_KWH / scale
                ll = max(1, self.total_laps - (self.lap - 1)); bn = 100 - self.e_base / pack * 100
                lim = c["row_soc"] + c["row_margin"] + c["row_margin_lap"] * ll
                rows.append("L%d %.0f/%.0f/%.0f%s" % (self.lap, self.proj_b, bn - ll * hh[-1]["e"] / pack * 100, lim, "R" if self.row_mode else ""))
        P._plan = pl
        r = fs.score(sc, track, fs.run(sc, track, step_fn=m.step))
        print("  %-4s tot %.2f soc %.2f dt %.2f ev %d | %s" % (name, r["total"], r["soc"], r["dt"], r["events"], " ".join(rows)))
