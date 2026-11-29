"""wf_mode_hotlap.py: healthy single-style stints with ONE hot lap inserted (false-entry test for wf_fast_x)."""
import json, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None
CFG = {"base": {}, "fast10": {"path": "wf_mode_variant.py", "wf_fast_x": 10},
       "fast15": {"path": "wf_mode_variant.py", "wf_fast_x": 15}, "fast20": {"path": "wf_mode_variant.py", "wf_fast_x": 20}}
CASES = []
for st, irm in (("liftco", 1.0), ("noisy", 1.25)):
    for hot in ("topt", "attack"):
        for L in (5, 8, 11, 14):
            CASES.append((st, irm, hot, L))
def work(c):
    global _track
    if _track is None: _track = fs.load_track()
    st, irm, hot, L = c
    out = {}
    for name, cfg in CFG.items():
        gen.build.rng = np.random.default_rng(355000 + L)
        plan = [(st, irm)] * 22; plan[L - 1] = (hot, irm)
        sc = gen.build(plan, name="hot", power_scale=1.0)
        m = h.fresh(**cfg)
        st_ = fs.run(sc, _track, step_fn=m.step); r = fs.score(sc, _track, st_)
        out[name] = (round(r["total"], 2), round(r["base_soc"], 1), bool(m._POLICY.row_mode), bool(r["fails"]), m._POLICY.n_limp)
    return c, out
if __name__ == "__main__":
    with Pool(8) as p:
        for c, o in p.map(work, CASES):
            print(c, o)
