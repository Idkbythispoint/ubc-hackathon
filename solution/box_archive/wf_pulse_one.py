"""wf_pulse_one.py <seed> '<json list of cfgs>' : score parts of one generated stint under several cfgs, with the price log."""
import sys, json, numpy as np
import fastsim as fs, gen, harness as h
tr = fs.load_track(); s = int(sys.argv[1])
sc = gen.random_scenario(np.random.default_rng(s), tr, idx=s)
for cfg in json.loads(sys.argv[2]):
    m = h.fresh(**cfg); r = fs.score(sc, tr, fs.run(sc, tr, step_fn=m.step)); P = m._POLICY
    print("%s %s laps %d base %.1f | total %.2f pace %.2f f1 %.2f chat %.2f dt %+.2f (est %.2f) ev %d row %s lamE %.0f" % (
        sc.kind, json.dumps(cfg), sc.logged_laps, r["base_soc"], r["total"], r["pace"], r["f1"], r["chatter"], r["dt"],
        P.dt_lost * 22.0 / P.total_laps, r["events"], P.row_mode, P.lam_e))
    print("   prices", " ".join("%.2g" % x[1] for x in P.log))
