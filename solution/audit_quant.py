"""audit_quant.py - the logged energy counter has 4 decimals (0.0001 kWh = 3.6 kW over 0.1 s), so the energy test.py books
on a no-cue row is quantised.  Residual r = booked logged step - logged power x 0.1 s.  How much do the submission's
coasted rows carry, and what would perfect knowledge of the residual be worth?"""
import numpy as np, fastsim as fs, harness as h
track = fs.load_track()
for sc in fs.load_public():
    a = sc.a; ce = a["cum_energy_kwh"]; p = np.maximum(0.0, a["dc_power_kw"])
    E = np.cumsum(p * 0.1 / 3600.0)
    off = np.median(ce - E)
    exact = np.mean(np.abs(np.round(E + off, 4) - ce) < 5e-5)
    dE = np.array(sc.dE); r = dE - p * 0.1 / 3600.0
    m = h.fresh(); st = fs.run(sc, track, step_fn=m.step, record=True); cue = st["rec"]["cue"].astype(int)
    thr = np.array(sc.thr); brk = np.array(sc.brk); co = (cue == 1) & (thr > 5) & (brk <= 1.0)
    print("%-17s decimals check: round(cumsum(power)+c,4)==counter on %.3f of rows | residual sd %.6f kWh | coasted rows %d, their residual sum %+.4f kWh (%+.3f %% SoC) | E|r| x coasted rows = %.4f kWh (%.2f %% SoC)" % (
        sc.name, exact, r[1:].std(), co.sum(), r[co].sum(), r[co].sum() / 5.04 * 100, np.abs(r[1:]).mean() * co.sum(), np.abs(r[1:]).mean() * co.sum() / 5.04 * 100))
print("predictability of the residual from the two previous ones (all rows; a strategy sees the previous logged step only on non-coast rows):")
for sc in fs.load_public():
    a = sc.a; p = np.maximum(0.0, a["dc_power_kw"]); dE = np.array(sc.dE); r = (dE - p * 0.1 / 3600.0)[3:]
    X = np.c_[np.r_[0, 0, r[:-2]], np.r_[0, r[:-1]], np.ones(len(r))][2:]; y = r[2:]
    beta = np.linalg.lstsq(X, y, rcond=None)[0]; res = y - X @ beta
    print("  %-17s lag1 corr %+.3f lag2 %+.3f | R^2 of 2-lag fit %.3f | E|r| %.6f -> E|r - fit| %.6f" % (
        sc.name, np.corrcoef(r[1:], r[:-1])[0, 1], np.corrcoef(r[2:], r[:-2])[0, 1], 1 - res.var() / y.var(), np.abs(y).mean(), np.abs(res).mean()))
