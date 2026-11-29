"""Reviewer's case 2: two public files stitched at a lap seam WITHOUT re-basing the logged
energy counter, so the scorer books one huge energy step at the seam."""
import numpy as np
import fastsim as fs, harness as h
track = fs.load_track(); pub = fs.load_public()
def stitch(a, b, lap_cut=11):
    A, B = pub[a], pub[b]
    ia = np.where(A.a["lap"] <= lap_cut)[0]; ib = np.where(B.a["lap"] > lap_cut)[0]
    cols = {c: np.concatenate([A.a[c][ia], B.a[c][ib]]) for c in fs.Scenario.COLS}
    cols["soc_pct"][:] = 100.0
    return fs.Scenario(cols=cols, name="ds%d+ds%d" % (a + 1, b + 1), ir_scale=max(A.ir_scale, B.ir_scale))
for a, b in ((1, 0), (0, 4), (2, 4), (4, 0), (3, 0), (1, 4)):
    sc = stitch(a, b)
    jump = float(np.max(np.diff(sc.a["cum_energy_kwh"])))
    base = fs.baseline(sc, track)
    line = "%-8s seam jump %+.2f kWh, no-cue finish %.1f %% |" % (sc.name, jump, base["norm_final_soc"])
    for label, path in (("before", "team_submission_pre_review.py"), ("now", None)):
        r = h.run(sc, track, path=path) if path else h.run(sc, track)
        P = r["policy"]
        line += " %s: %s soc %.2f minV %.0f ev %d score %.1f kpow %.2f derate %d |" % (
            label, "FAIL" + str(r["fails"]) if r["fails"] else "ok", r["soc"], r["min_v"], r["events"], r["total"], P.k_pow, P.n_derate)
    print(line)
