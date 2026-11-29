"""wf_verify_row1_pub.py: unchanged policy on the five public files: score, dt, n_row, derate ticks, gain."""
import fastsim as fs, harness as h
T = fs.load_track()
for sc in fs.load_public():
    m = h.fresh(); P = m._POLICY
    r = fs.score(sc, T, fs.run(sc, T, step_fn=m.step))
    print("%-22s total %.2f pace %.2f en %.2f dt %.2f gain %.2f n_row %5d derate %4d minV %.1f" % (
        sc.name, r["total"], r["pace"], r["energy"], r["dt"], r["soc"] - r["base_soc"], P.n_row, P.n_derate, r["min_v"]))
