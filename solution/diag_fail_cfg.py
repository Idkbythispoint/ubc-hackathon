"""Row-by-row trace around every voltage-gate dip of given stints.  usage: diag_fail.py <std|extreme|noise> seed [seed ...]"""
import sys, numpy as np
import fastsim as fs, gen, harness as h
track = fs.load_track()
suite = sys.argv[1]
for seed in map(int, sys.argv[2:]):
    rng = np.random.default_rng(seed)
    if suite == "extreme":
        gen.ENDGAME_RANGE = (5.30, 5.60); sc = gen.random_scenario(rng, track, kind="endgame", idx=seed)
    else:
        gen.ENDGAME_RANGE = (5.05, 5.30); sc = gen.random_scenario(rng, track, idx=seed)
    if suite == "noise":
        sc.cur = (np.asarray(sc.cur) + np.random.default_rng(seed + 7).normal(0, 4.0, sc.n)).tolist()
    m = h.fresh(**__import__("json").loads(__import__("os").environ.get("CFG", "{}"))); P = m._POLICY; log = []
    def step(tel, trk):
        out = m.step(tel, trk)
        log.append((out["lift_cue"], out["cue_reason"], P.k_pow, P.k_fast, max(P.r_est, P.r_now), P.cal_fresh, tel["bus_voltage_v"]))
        return out
    st = fs.run(sc, track, step_fn=step, record=True); rec = st["rec"]
    bad = np.where(rec["volt"] < 392.0)[0]
    print("seed", seed, "scale %.3f" % sc.power_scale, "n bad", len(bad), "min %.1f" % rec["volt"].min())
    print("  plan:", " ".join("%s%s" % (a[:2], "*" if b > 1.1 else "") for a, b in sc.plan))
    shown = 0; last = -99
    for i in bad:
        if i - last > 3 and shown < 3:
            shown += 1
            for j in range(i - 5, i + 2):
                print("   i %6d lap %2d d %6.1f thr %5.1f brk %4.1f cur %6.1f pwr %5.1f simp %5.1f soc %5.2f volt %6.1f r %.3f | cue %d %-6s kpow %.3f kfast %.3f r_used %.3f fresh %2d vbus %.1f" % (
                    j, sc.lap[j], sc.lapd[j], sc.thr[j], sc.brk[j], sc.cur[j], sc.pwr[j], rec["p"][j], rec["soc"][j], rec["volt"][j], sc.rint[j], *log[j]))
            print()
        last = i
