"""wf2_derate_fcacc.py <n> <seed0> <kinds> [cfg json]

Accuracy of the causal derate forecast (wf2_fc 2) with ka = kb = 0, i.e. the shipped behaviour:
at each row-mode lap start, forecast forced saving / seconds over the remaining laps against what the
same run then really booked on forced rows (policy's own tabulated values) from that lap to the finish."""
import sys, json, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None


def work(args):
    global _track
    seed, kind, cfg = args
    if _track is None:
        _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, kind=None if kind == "mix" else kind, idx=seed)
    c = {"path": "wf2_derate_variant.py", "wf2_fc": 2}
    c.update(cfg)
    path = c.pop("path")
    m = h.fresh(path=path, **c)
    r = fs.score(sc, _track, fs.run(sc, _track, step_fn=m.step))
    p = m._POLICY
    rec = [[x.get("der_s", 0.0), x.get("der_t", 0.0)] for x in p.lap_hist] + [[p.der_s, p.der_t]]
    plan = sc.plan
    st_final = next(L for L in range(22, 0, -1) if plan[L - 1] != plan[21]) + 1 if any(q != plan[21] for q in plan) else 1
    rows = []
    for (L, fs_, ft_, price, gain, dt) in p.fc_log:
        ts = sum(q[0] for q in rec[L - 1:]); tt = sum(q[1] for q in rec[L - 1:])
        rows.append((L, fs_, ft_, ts, tt, 22 - L + 1, 1.0 if L >= st_final else 0.0))
    return seed, kind, r["total"], rows


if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2]); kinds = sys.argv[3].split(",")
    cfg = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}
    jobs = [(s, kind, cfg) for ki, kind in enumerate(kinds) for s in range(s0 + ki * n, s0 + ki * n + n)]
    with Pool(24) as pool:
        res = pool.map(work, jobs, chunksize=1)
    R = [row for x in res for row in x[3]]
    A = np.array(R)
    print("lap starts in row mode: %d" % len(A))
    for lo, hi in ((1, 3), (4, 6), (7, 10), (11, 14), (15, 22)):
        sel = A[(A[:, 5] >= lo) & (A[:, 5] <= hi)]
        if len(sel) == 0:
            continue
        act = sel[:, 3] > 0.05
        print("laps left %2d-%2d: n %4d | forecast save %.3f true %.3f (corr %.2f) | forecast s %.3f true %.3f (corr %.2f) | true>0.05: %d, forecast>0.05 of those %d, false alarms %d" % (
            lo, hi, len(sel), sel[:, 1].mean(), sel[:, 3].mean(), np.corrcoef(sel[:, 1], sel[:, 3])[0, 1] if sel[:, 1].std() > 0 and sel[:, 3].std() > 0 else 0,
            sel[:, 2].mean(), sel[:, 4].mean(), np.corrcoef(sel[:, 2], sel[:, 4])[0, 1] if sel[:, 2].std() > 0 and sel[:, 4].std() > 0 else 0,
            int(act.sum()), int((act & (sel[:, 1] > 0.05)).sum()), int((~act & (sel[:, 1] > 0.05)).sum())))
        for fl, lab in ((1.0, "final style already running"), (0.0, "final style not yet started")):
            q = sel[sel[:, 6] == fl]
            if len(q) > 2 and q[:, 1].std() > 0 and q[:, 3].std() > 0:
                print("      %-28s n %4d | forecast save %.3f true %.3f corr %.2f" % (lab, len(q), q[:, 1].mean(), q[:, 3].mean(), np.corrcoef(q[:, 1], q[:, 3])[0, 1]))
