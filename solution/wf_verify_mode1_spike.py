"""wf_verify_mode1_spike.py: false-entry stress for wf_fast_x. Healthy stints (liftco / noisy / topt) at several
power scales with ONE hot lap (attack or push) inserted at lap L. Compares base vs fast15 (and fast10)."""
import sys, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None
CFG = {"base": {}, "fast15": {"path": "wf_mode_variant.py", "wf_fast_x": 15}, "fast10": {"path": "wf_mode_variant.py", "wf_fast_x": 10}}
CASES = []
for st, irm in (("liftco", 1.0), ("noisy", 1.25), ("topt", 1.25)):
    for ps in (1.0, 1.06, 1.12, 1.18):
        for hot in ("attack", "push"):
            for L in (3, 5, 7, 9, 11, 13, 15):
                CASES.append((st, irm, ps, hot, L))
def work(c):
    global _track
    if _track is None: _track = fs.load_track()
    st, irm, ps, hot, L = c
    out = {}
    for name, cfg in CFG.items():
        gen.build.rng = np.random.default_rng(356700 + L)
        plan = [(st, irm)] * 22; plan[L - 1] = (hot, irm)
        sc = gen.build(plan, name="spike", power_scale=ps)
        m = h.fresh(**cfg)
        r = fs.score(sc, _track, fs.run(sc, _track, step_fn=m.step))
        out[name] = (round(r["total"], 2), round(r["base_soc"], 1), bool(m._POLICY.row_mode), bool(r["fails"]), round(r["min_v"], 1), round(r["soc"], 2))
    return c, out
if __name__ == "__main__":
    with Pool(8) as p:
        res = p.map(work, CASES, chunksize=1)
    for name in list(CFG)[1:]:
        d = [o[name][0] - o["base"][0] for c, o in res]
        print("%s minus base over %d cases: mean %+.3f, %d differ, worst %+.2f best %+.2f, fails %d (base %d), minV %.1f (base %.1f), minSoC %.2f (base %.2f)" % (
            name, len(d), np.mean(d), sum(abs(x) > 0.01 for x in d), min(d), max(d), sum(o[name][3] for c, o in res), sum(o["base"][3] for c, o in res),
            min(o[name][4] for c, o in res), min(o["base"][4] for c, o in res), min(o[name][5] for c, o in res), min(o["base"][5] for c, o in res)))
        for c, o in res:
            if abs(o[name][0] - o["base"][0]) > 0.01: print("   ", c, "base", o["base"], name, o[name])
