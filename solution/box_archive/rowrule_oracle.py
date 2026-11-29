"""Oracle test of a row-by-row marginal rule (uses the true logged speed and power of the row):
coast on a row if the speed it gives up, valued at `price` (% SoC per second), is worth less than the energy saved.
mode 'all': every such row (chatter ignored).  Voltage rows are always coasted."""
import sys, math, numpy as np
import fastsim as fs
track = fs.load_track(); pub = fs.load_public()
M, RHO, CDA, CRR, G = 295.0, 1.2, 1.1, 0.015, 9.81
import team_submission as ts
RHO, CDA, CRR = ts.RHO, ts.CDA, ts.CRR
def make(sc, price, pmin=0.0):
    st = {"i": 0}
    def step(tel, trk):
        i = st["i"]; st["i"] += 1
        thr, brk = sc.thr[i], sc.brk[i]
        if not (thr > 5 and brk <= 1): return {"lift_cue": 0}
        v = tel["speed_kmh"] / 3.6; ref = sc.speed[i] / 3.6; p = max(0.0, sc.pwr[i])
        a_c = -(0.5 * RHO * CDA * v * v + CRR * M * G + M * G * trk["grade_pct"] / 100.0) / M
        vd = 0.75 * v + 0.25 * ref; vc = max(1.0, v + a_c * 0.1)
        # voltage
        voc = ts.ocv(tel["soc_pct"]); r = sc.rint[i]
        catch = min(12.0, M * vd * max(0.0, ref - vd) / 0.1 / 1000.0)
        pw = min(75.0, p + 0.15 * catch) * 1000.0
        disc = voc * voc - 4 * r * pw
        vt = voc - (voc - math.sqrt(disc)) / 2 if disc > 0 else 0
        if vt < 392.5: return {"lift_cue": 1}
        g = max(0.0, vd - vc)
        loss_s = 4.0 * g * 0.1 / max(1.0, ref)            # time this row's coast costs (gap decays 25 %/tick)
        save_pct = (p + 0.15 * catch - 0.15) * 0.1 / 181.44
        return {"lift_cue": 1 if (p >= pmin and loss_s * price <= save_pct) else 0}
    return step
W = [1, 1, 1.2, 1.2, 1.1]
for price in (0.5, 1.0, 1.5, 2.5, 4.0, 8.0, 20.0, 1e9):
    line = "price %-7g" % price; tot = 0
    for sc, w in zip(pub, W):
        r = fs.score(sc, track, fs.run(sc, track, step_fn=make(sc, price)))
        tot += r["total"] * w
        line += " | %s %.1f (dt %+.1f gain %+.1f pace %.1f en %.1f ch %.1f f1 %.1f%s)" % (sc.name[:3], r["total"], r["dt"], r["soc"] - r["base_soc"], r["pace"], r["energy"], r["chatter"], r["f1"], " FAIL" if r["fails"] else "")
    print(line, "| weighted %.2f" % (tot / 5.5))
