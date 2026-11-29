"""merge_diag.py '<cfg json>' seed,seed,...  - driver_mode_v2 on chosen generated stints: protective rule breaks."""
import sys, json
import numpy as np
import fastsim as fs, gen
import merge_lib as ml
cfg = json.loads(sys.argv[1]); seeds = [int(s) for s in sys.argv[2].split(",")]
tr = fs.load_track()
for s in seeds:
    sc = gen.random_scenario(np.random.default_rng(s), tr, kind=None, idx=s)
    m = ml.fresh_v2(cfg)
    st = fs.run(sc, tr, step_fn=m.step, record=True); rec = st.pop("rec"); r = fs.score(sc, tr, st)
    P = m._POLICY
    print(s, sc.kind, "total %.2f minV %.1f soc %.2f dt %.2f" % (r["total"], r["min_v"], r["soc"], r["dt"]), P.viol, {k: v for k, v in P.n.items()})
    for x in P.viol_log[:40]:
        print("    ", x)
