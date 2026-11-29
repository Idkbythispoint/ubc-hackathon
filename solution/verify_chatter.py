"""verify_chatter.py - claims 2 (viterbi_exact charges what the scorer charges) and 3 (hb.score alignment, block stats)."""
import itertools, json, sys, time
import numpy as np
import hind_blocks2 as hb
from hind_blocks3 import viterbi_exact
import verify_common as vc

NAME = sys.argv[1] if len(sys.argv) > 1 else "ds1_unmanaged"
rng = np.random.default_rng(7)
out = {}

# ---------------------------------------------------------------- 2a: brute force optimality of the DP (small n)
def objective(val, cue, far, c):
    return float(np.dot(val, cue)) - c * vc.events_dp_assumed(cue, far)

worst = 0.0; n_inst = 0; n_bad = 0; n_bad_scorer = 0
t0 = time.time()
for it in range(400):
    n = int(rng.integers(5, 13))
    val = rng.normal(0, 1, n)
    c = float(rng.uniform(0, 1.5))
    far = np.zeros(n, bool)
    for _ in range(int(rng.integers(0, 3))):
        a = int(rng.integers(0, n)); far[a:a + int(rng.integers(1, 3))] = True
    cue = viterbi_exact(val, c, far)
    best = max(objective(val, np.array(s), far, c) for s in itertools.product((0, 1), repeat=n))
    got = objective(val, cue, far, c)
    worst = max(worst, best - got); n_inst += 1
    if best - got > 1e-9:
        n_bad += 1
out["bruteforce"] = dict(instances=n_inst, dp_suboptimal=n_bad, worst_gap=worst, secs=round(time.time() - t0, 1))
print("2a brute force:", out["bruteforce"], flush=True)

# ---------------------------------------------------------------- 2b/3: scorer comparisons
off = vc.patch(NAME)
dnb, far = vc.dnb_far(NAME)
_, _, df, tdf, f1v, laps, lap, dist = hb.load(NAME)
n = len(df)
first_far = np.flatnonzero(far & ~np.r_[False, far[:-1]])          # first row beyond 90 m of each far run
first_near = np.flatnonzero(~far & np.r_[False, far[:-1]])         # first near row after a far run

arrays = {}
# run-structured random cue
x = np.zeros(n, np.int8); i = 0; s = 0
while i < n:
    L = int(rng.geometric(1 / 8.0)); x[i:i + L] = s; s ^= 1; i += L
arrays["random_runs"] = x
# switches exactly on the first far row and on the first near row after it
y = np.zeros(n, np.int8)
for a in first_far:
    y[a:a + 3] = 1            # on at first far row (free), stays on into near region? -> far runs are >=3 rows
y2 = y.copy()
for a in first_near:
    y2[a] = 1 - y2[a - 1] if a > 0 else 1
arrays["switch_on_first_far"] = y
arrays["switch_on_first_far_and_first_near"] = y2
# switches in the final approach (unbooked by the scorer)
z = arrays["random_runs"].copy(); last_far = np.flatnonzero(far)[-1]
z[last_far + 1:] = (np.arange(n - last_far - 1) // 3) % 2
arrays["random_runs_flicker_last_approach"] = z
# plans from recorded row values
rec = hb.record(NAME)
for p, c in ((3.0, 0.02), (2.6, 0.045)):
    v = hb.values(NAME, rec, p)
    arrays["vit_whole_p%.1f_c%.3f" % (p, c)] = viterbi_exact(v, c, far)
    cat = np.zeros(n, np.int8); per_lap_assumed = 0
    for L in range(1, laps + 1):
        k = np.flatnonzero(lap == L)
        cl = viterbi_exact(v[k], c, far[k]); cat[k] = cl
        per_lap_assumed += vc.events_dp_assumed(cl, far[k])
    arrays["vit_perlap_p%.1f_c%.3f" % (p, c)] = cat
    out["perlap_assumed_p%.1f_c%.3f" % (p, c)] = per_lap_assumed

rows = []
for key, cue in arrays.items():
    del vc.CAP[:]
    r = hb.score(NAME, cue)
    mod = vc.CAP[-1]                                   # second simulate_trace call = the strategy pass
    trace_cue = mod["trace"]["lift_cue"].values
    ev_own, unbooked = vc.events_scorer_rule(cue, dnb)
    ev_dp = vc.events_dp_assumed(cue, far)
    bl = vc.blocks(cue)
    ln = np.array([b - a for a, b in bl]) * 0.1035
    tt = mod["trace"]["time_s"].values; rowdur = np.diff(np.r_[0.0, tt])
    ln_true = np.array([rowdur[a:b].sum() for a, b in bl])
    gp = np.array([bl[j + 1][0] - bl[j][1] for j in range(len(bl) - 1)]) * 0.1035
    row = dict(array=key, scorer_events=r["events"], own_events=ev_own, unbooked_last=unbooked, dp_assumed=ev_dp,
               perlap_assumed=out.get("perlap_assumed_" + key[11:]) if key.startswith("vit_perlap") else None,
               step_calls=[cp["calls"] for cp in vc.CAP], n=n, trace_equals_input=bool(np.array_equal(trace_cue, (cue > 0).astype(int))),
               blocks_hb=r["blocks"], blocks_own=len(bl) / laps, med_on_hb=r["med_on"], med_on_own=float(np.median(ln)) if len(ln) else 0.0,
               med_on_trace_time=float(np.median(ln_true)) if len(ln) else 0.0, med_gap_hb=r["med_gap"], med_gap_own=float(np.median(gp)) if len(gp) else 99.0,
               total=r["total"])
    rows.append(row); print(json.dumps(row), flush=True)
out["rows"] = rows
json.dump(out, open(hb.os.path.join(hb.HERE, "runs_local", "verify_chatter_%s.json" % NAME), "w"), indent=1)
