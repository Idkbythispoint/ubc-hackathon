"""Final checks: (a) hidden-file branch of the official scorer on generated endgame stints,
(b) gate failures on stints from seeds never used before, (c) range of prices the brain emits."""
import os, sys, shutil, subprocess
import numpy as np, pandas as pd
from multiprocessing import Pool
import fastsim as fs, gen, harness as h

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TMP = os.path.join(HERE, "_hidden_check")
_track = None

def write_hidden(sc, folder):
    os.makedirs(folder, exist_ok=True)
    shutil.copy(os.path.join(ROOT, "Data for Algorithm", "track.csv"), folder)
    d = {c: sc.a[c] for c in fs.Scenario.COLS}
    df = pd.DataFrame(d)
    df.insert(0, "time_s", np.arange(len(df)) * 0.1)
    df["stint_phase"] = np.where(sc.phase_ir > 1.1, "PHASE4_NOISY_HIGH_IR", "PHASE1_BASE")
    df.to_csv(os.path.join(folder, "BC_Hacks_hidden_judging_stress_test.csv"), index=False)

def work(args):
    seed, cfg = args
    global _track
    if _track is None: _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, idx=seed)
    m = h.fresh(**cfg)
    lo = [9e9]; hi = [0.0]
    def step(tel, trk):
        out = m.step(tel, trk)
        p = out["price"]
        if p < lo[0]: lo[0] = p
        if p > hi[0]: hi[0] = p
        return out
    r = fs.score(sc, _track, fs.run(sc, _track, step_fn=step))
    return (seed, sc.kind, r["total"], tuple(r["fails"]), r["soc"], r["min_v"], lo[0], hi[0], r["base_soc"])

if __name__ == "__main__":
    track = fs.load_track()
    import json
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    cfgs = json.loads(sys.argv[2]) if len(sys.argv) > 2 else [{}]
    pub = fs.load_public()
    with Pool(24) as pool:
        for cfg in cfgs:
            tot = 0; row = []; pr = []
            for sc, w in zip(pub, [1, 1, 1.2, 1.2, 1.1]):
                m = h.fresh(**cfg); ps = []
                def step(tel, trk, m=m, ps=ps):
                    out = m.step(tel, trk); ps.append(out["price"]); return out
                r = fs.score(sc, track, fs.run(sc, track, step_fn=step)); tot += r["total"] * w
                row.append(round(r["total"], 2)); pr.append("%.2f-%.2f" % (min(ps), max(ps)))
            print(cfg, "PUBLIC", row, "weighted %.2f" % (tot / 5.5), "| price ranges", pr)
            res = pool.map(work, [(s_, cfg) for s_ in range(50000, 50000 + n)], chunksize=4)
            for kind in ("single", "composite", "endgame", "ALL"):
                rr = [r for r in res if kind == "ALL" or r[1] == kind]
                print("   %-9s n %4d mean %.2f gate fails %d | price min %.3f max %.3f | min final SoC %.2f min V %.1f" % (
                    kind, len(rr), np.mean([r[2] for r in rr]), sum(1 for r in rr if r[3]),
                    min(r[6] for r in rr), max(r[7] for r in rr), min(r[4] for r in rr), min(r[5] for r in rr)))
            bad = [r for r in res if r[3]]
            if bad: print("   FAILS:", [(r[0], r[3], round(r[5], 1)) for r in bad[:20]])
    if len(sys.argv) > 3: sys.exit()
    # (a) hidden-file branch through the official command line, 3 endgame stints
    for seed in (50001, 50002, 50003):
        sc = gen.random_scenario(np.random.default_rng(seed), track, kind="endgame", idx=seed)
        folder = os.path.join(TMP, str(seed)); write_hidden(sc, folder)
        m = h.fresh(); r = fs.score(sc, track, fs.run(sc, track, step_fn=m.step))
        out = subprocess.run([sys.executable, "-W", "ignore", os.path.join(ROOT, "test.py"), "--strategy",
                              os.path.join(HERE, "team_submission.py"), "--data-dir", folder, "--hidden-only",
                              "--plots-dir", os.path.join(folder, "plots")], capture_output=True, text=True, encoding="utf-8", errors="ignore")
        line = [l for l in out.stdout.splitlines() if l.startswith("hidden_stress")]
        print("seed %d fastsim: total %.2f base SoC %.1f -> %.1f minV %.0f fails %s" % (seed, r["total"], r["base_soc"], r["soc"], r["min_v"], r["fails"]))
        print("          official:", line[0] if line else out.stdout[-600:] + out.stderr[-1500:])
