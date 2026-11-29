"""merge_check_planner.py - driver_mode_v2.plan_multi against dm_edges.viterbi_min (c = 0) and its bisection."""
import time
import numpy as np
from dm_edges import viterbi_min
import driver_mode_v2 as v2


def obj(v, cue, lam):
    e = np.diff(np.concatenate([[0], cue]))
    return float(v[cue == 1].sum()) - lam * int((e == 1).sum())


def runs_ok(cue, m):
    e = np.flatnonzero(np.diff(np.concatenate([[cue[0] ^ 1], cue, [cue[-1] ^ 1]])) != 0)
    ln = np.diff(e)
    inner = ln[1:-1] if len(ln) > 2 else ln[:0]
    first_ok = cue[0] == 0 or ln[0] >= m       # the lap starts off, so a first on-run must be complete
    return bool((inner >= m).all() and (first_ok or len(ln) == 1))


def edges_budget(v, far, m, nmax):
    cue = viterbi_min(v, 0.0, far, m)
    if int((np.diff(np.concatenate([[0], cue])) == 1).sum()) > nmax:
        lo, hi = 0.0, 0.4; best = None
        for _ in range(9):
            mid = 0.5 * (lo + hi); cu = viterbi_min(v, 0.0, far, m, mid)
            if int((np.diff(np.concatenate([[0], cu])) == 1).sum()) <= nmax:
                hi = mid; best = cu
            else:
                lo = mid
        cue = best if best is not None else viterbi_min(v, 0.0, far, m, hi)
    return cue


rng = np.random.default_rng(1)
worst = 0.0; same = 0; N = 300; bad = 0
for it in range(N):
    n = int(rng.integers(8, 120)); m = int(rng.integers(1, 8)); lam = float(rng.choice([0.0, rng.uniform(0, 0.5)]))
    v = rng.normal(-0.05, 0.3, n); far = rng.random(n) < 0.3
    a = viterbi_min(v, 0.0, far, m, lam) if (m > 1 or lam > 0) else viterbi_min(v, 0.0, far, 2, lam) * 0
    if m <= 1 and lam == 0.0:
        a = (v > 0).astype(np.int8)
    fw = v2._forward(v[None, :], lam, m); b = v2._backtrack(fw, 0)
    oa, ob = obj(v, a, lam), obj(v, b, lam)
    worst = max(worst, abs(oa - ob)); same += int((a == b).all())
    if abs(oa - ob) > 1e-9 or abs(ob - fw["val"][0]) > 1e-9 or not runs_ok(b, m):
        bad += 1
        print("MISMATCH", it, n, m, lam, oa, ob, fw["val"][0], runs_ok(b, m))
print("random DP: %d cases, objective max |diff| %.2e, identical cues %d, bad %d" % (N, worst, same, bad))

# budget planner on realistic sizes: 960 rows, m 6, nmax 12, many prices at once
same = 0; tot = 0; t_old = 0.0; t_new = 0.0; worst = 0.0
for it in range(12):
    n = 960
    save = np.abs(rng.normal(0.002, 0.002, n)); loss = rng.normal(0.004, 0.004, n); fv = np.where(rng.random(n) < 0.3, 12.8, -4.0) / (22 * 700)
    acts = rng.random(n) < 0.8
    V = np.array([np.where(acts, save + fv - p * loss, fv) for p in v2.PR])
    t0 = time.time(); B = v2.plan_multi(V, 6, 12); t_new += time.time() - t0
    for j in range(0, len(v2.PR), 4):
        t0 = time.time(); A = edges_budget(V[j], np.zeros(n, bool), 6, 12); t_old += time.time() - t0
        tot += 1; same += int((A == B[j]).all())
        worst = max(worst, abs(obj(V[j], A, 0) - obj(V[j], B[j], 0)))
print("budget planner: %d (lap, price) cases, identical cues %d, max |sum value diff| %.2e; time new %.2f s for 12 laps x 35 prices, old %.2f s for %d plans"
      % (tot, same, worst, t_new, t_old, tot))
