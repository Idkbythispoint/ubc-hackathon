"""st_timing.py - per-step run time of a strategy file on public stints (test.py's packets via human_sim, perfect driver).
  st_timing.py <file> [dsN ...]"""
import sys, time
import numpy as np
import human_sim as hs
import ha_eval as he
f = sys.argv[1]; want = sys.argv[2:] or ["ds1", "ds5"]
for k, sc in hs.public().items():
    if not any(k.startswith(w) for w in want):
        continue
    m = he.make({"file": f}); T = []
    def step(tel, trk):
        t0 = time.perf_counter(); o = m.step(tel, trk); T.append(time.perf_counter() - t0); return o
    hs.run(sc, hs.track(), step_fn=step, human=hs.load_levels()["perfect"], rng=np.random.default_rng(0))
    T = np.array(T) * 1000.0
    print("%s %s steps %d mean %.3f ms p99 %.2f ms max %.2f ms" % (f, k, len(T), T.mean(), np.percentile(T, 99), T.max()))
