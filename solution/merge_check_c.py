"""merge_check_c.py - driver_mode_v2.plan_multi_c against dm_edges.viterbi_min with switch cost c > 0."""
import numpy as np
from dm_edges import viterbi_min
import driver_mode_v2 as v2
rng = np.random.default_rng(2); N = 300; worst = 0.0; same = 0; bad = 0


def score(v, cue, far, c, lam):
    # the DP's own objective: values - lam per block - c per switch beyond 2 in an approach (far rows free, reset)
    tot = float(v[cue == 1].sum()); prev = 0; k = 0; nb = 0
    for t in range(len(v)):
        if cue[t] != prev:
            if far[t]:
                k = 0
            else:
                if k >= 2:
                    tot -= c
                k = min(2, k + 1)
            if cue[t] == 1:
                nb += 1
        elif far[t]:
            k = 0
        prev = cue[t]
    return tot - lam * nb


for it in range(N):
    n = int(rng.integers(8, 90)); m = int(rng.integers(2, 7)); c = float(rng.uniform(0.0, 0.3)); lam = float(rng.choice([0.0, rng.uniform(0, 0.3)]))
    v = rng.normal(-0.02, 0.3, n); far = rng.random(n) < 0.25
    a = viterbi_min(v, c, far, m, lam)
    fw = v2._forward_c(v[None, :], lam, m, c, far); b = v2._backtrack_c(fw, 0)
    sa, sb = score(v, a, far, c, lam), score(v, b, far, c, lam)
    worst = max(worst, abs(sa - sb)); same += int((a == b).all())
    if abs(sa - sb) > 1e-9 or abs(sb - fw["val"][0]) > 1e-9:
        bad += 1; print("MISMATCH", it, n, m, c, lam, sa, sb, fw["val"][0])
print("c-DP: %d cases, objective max |diff| %.2e, identical cues %d, bad %d" % (N, worst, same, bad))
