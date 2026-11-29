"""official_suite.py <n> <seed0> [kind]: the OFFICIAL scorer's full suite (5 public files + a hidden file) for the
never-cue baseline and for team_submission.py, with generated stints standing in for the hidden file.
Prints the scorer's own 'Weighted Auto Score' for both and their ratio, stint by stint."""
import os, sys, shutil, subprocess, json
import numpy as np, pandas as pd
from multiprocessing import Pool
import fastsim as fs, gen
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "Data for Algorithm"); TMP = os.path.join(HERE, "_suite_check")
_track = None
def run(folder, strat, tag):
    js = os.path.join(folder, tag + ".json")
    out = subprocess.run([sys.executable, "-W", "ignore", os.path.join(ROOT, "test.py"), "--strategy", os.path.join(HERE, strat),
                          "--data-dir", folder, "--plots-dir", os.path.join(folder, "plots_" + tag), "--json-out", js],
                         capture_output=True, text=True, encoding="utf-8", errors="ignore")
    d = json.load(open(js))
    hid = [s for s in d["scenarios"] if "hidden" in json.dumps(s)]
    line = [l for l in out.stdout.splitlines() if l.startswith("hidden_stress")]
    return d["weighted_auto_score_85"], d["scenarios_evaluated"], (line[0] if line else "?")
def work(args):
    global _track
    seed, kind = args
    if _track is None: _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, idx=seed, **({"kind": kind} if kind else {}))
    folder = os.path.join(TMP, "w%d" % os.getpid()); os.makedirs(folder, exist_ok=True)
    for f in os.listdir(DATA):
        if not os.path.exists(os.path.join(folder, f)): shutil.copy(os.path.join(DATA, f), folder)
    df = pd.DataFrame({c: sc.a[c] for c in fs.Scenario.COLS}); df.insert(0, "time_s", np.arange(len(df)) * 0.1)
    df["stint_phase"] = np.where(sc.phase_ir > 1.1, "PHASE4_NOISY_HIGH_IR", "PHASE1_BASE")
    df.to_csv(os.path.join(folder, "BC_Hacks_hidden_judging_stress_test.csv"), index=False)
    b = run(folder, "baseline_zero.py", "base"); o = run(folder, "team_submission.py", "ours")
    return seed, sc.kind, b, o
if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2]); kind = sys.argv[3] if len(sys.argv) > 3 else None
    with Pool(12) as pool:
        res = pool.map(work, [(s, kind) for s in range(s0, s0 + n)], chunksize=1)
    rat = []
    for seed, k, b, o in res:
        hb = b[2].split(); ho = o[2].split()
        r = o[0] / b[0]; rat.append((r, b[0], o[0], hb[1], float(hb[-1]), float(ho[-1]), ho[1]))
        print("%d %-9s scenarios %d | never-cue: suite %.2f hidden %s %s | ours: suite %.2f hidden %s %s | ratio %.2f" % (
            seed, k, o[1], b[0], hb[1], hb[-1], o[0], ho[1], ho[-1], r), flush=True)
    a = np.array([(x[0], x[1], x[2], x[4], x[5]) for x in rat])
    print("ALL n %d: never-cue suite mean %.2f, ours %.2f, ratio of means %.2f, stints with ratio >= 2: %d" % (len(a), a[:, 1].mean(), a[:, 2].mean(), a[:, 2].mean() / a[:, 1].mean(), (a[:, 0] >= 2).sum()))
    f = np.array([x[3] == "FAIL" for x in rat])
    for name, m in (("never-cue FAILS the hidden gates", f), ("never-cue passes the hidden gates", ~f)):
        if m.any():
            print("  %s (n %d): never-cue suite %.2f, ours %.2f, ratio %.2f (min %.2f max %.2f); ours on hidden %.2f, never-cue on hidden %.2f; ours hidden fails %d" % (
                name, m.sum(), a[m, 1].mean(), a[m, 2].mean(), a[m, 2].mean() / a[m, 1].mean(), a[m, 0].min(), a[m, 0].max(), a[m, 4].mean(), a[m, 3].mean(),
                sum(1 for x, mm in zip(rat, m) if mm and x[6] != "PASS")))
