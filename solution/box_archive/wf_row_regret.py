"""wf_row_regret.py <n> <seed0> <kinds: endgame,composite,single,mix> '<json {name: cfg}>' [out.json]

Paired comparison like regret2.py, but: Pool(8), stints drawn per kind (n seeds per kind; "mix" = generator's own mix),
and a separate paired difference on the stints where the FIRST variant used row mode (n_row > 500).
Every cfg may carry "path" (variant file)."""
import sys, json, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None


def work(args):
    global _track
    seed, kind, name, cfg = args
    if _track is None:
        _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, kind=None if kind == "mix" else kind, idx=seed)
    cfg = dict(cfg)
    path = cfg.pop("path", None)
    m = h.fresh(path=path, **cfg)
    r = fs.score(sc, _track, fs.run(sc, _track, step_fn=m.step))
    p = m._POLICY
    return (seed, kind, name, r["total"], r["pace"], r["energy"], r["f1"], r["chatter"], bool(r["fails"]), r["dt"], r["min_v"],
            r["soc"], r["soc"] - r["base_soc"], p.n_row, p.n_derate)


if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2]); kinds = sys.argv[3].split(","); V = json.loads(sys.argv[4])
    outp = sys.argv[5] if len(sys.argv) > 5 else None
    jobs = []
    for ki, kind in enumerate(kinds):
        for s in range(s0 + ki * n, s0 + ki * n + n):
            for k, c in V.items():
                jobs.append((s, kind, k, c))
    with Pool(8) as pool:
        res = pool.map(work, jobs, chunksize=1)
    if outp:
        json.dump(res, open(outp, "w"))
    names = list(V)
    per = {}
    for r in res:
        per.setdefault(r[2], {})[(r[0], r[1])] = r
    keys = sorted(per[names[0]])
    rowkeys = [k for k in keys if per[names[0]][k][13] > 500]
    print("stints %d, row-mode (first variant) %d" % (len(keys), len(rowkeys)))
    for name in names:
        A = np.array([per[name][k][3:8] + (per[name][k][9],) for k in keys])
        R = np.array([per[name][k][3:8] + (per[name][k][9],) for k in rowkeys]) if rowkeys else np.zeros((1, 6))
        fails = sum(per[name][k][8] for k in keys)
        print("%-12s ALL %.3f | row stints %.3f (pace %.2f en %.2f f1 %.2f ch %.2f dt %.2f) | fails %d minV %.1f minSoC %.2f derate/stint %.0f" % (
            name, A[:, 0].mean(), R[:, 0].mean(), R[:, 1].mean(), R[:, 2].mean(), R[:, 3].mean(), R[:, 4].mean(), R[:, 5].mean(),
            fails, min(per[name][k][10] for k in keys), min(per[name][k][11] for k in keys),
            np.mean([per[name][k][14] for k in keys])), flush=True)
        for kind in kinds:
            kk = [k for k in keys if k[1] == kind]
            print("      %-9s %.3f" % (kind, np.mean([per[name][k][3] for k in kk])), end="")
        print()
    for name in names[1:]:
        for lab, ks in (("all", keys), ("row", rowkeys)):
            if len(ks) < 2:
                continue
            d = np.array([per[name][k][3] - per[names[0]][k][3] for k in ks])
            print("%-12s - %s [%s]: %+.3f +- %.3f (paired SE, n %d), %d differ, worst %+.2f best %+.2f" % (
                name, names[0], lab, d.mean(), d.std(ddof=1) / len(d) ** 0.5, len(d), int((np.abs(d) > 0.01).sum()), d.min(), d.max()), flush=True)
