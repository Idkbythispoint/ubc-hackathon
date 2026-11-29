"""audit_de.py - does the logged energy step (what test.py books on a no-cue row) match logged power x 0.1 s?  Rows where it
does not are rows whose coasting value the strategy cannot see from current and voltage."""
import numpy as np, fastsim as fs
for sc in fs.load_public():
    dE = np.array(sc.dE) * 3600.0 / 0.1; p = np.maximum(0.0, np.array(sc.pwr)); cur = np.array(sc.cur)
    thr = np.array(sc.thr); brk = np.array(sc.brk); acts = (thr > 5) & (brk <= 1)
    r = dE[1:] - p[1:]
    print("%-17s row0 dE %.4f kWh | dE-kW vs logged kW on acting rows: mean %+.3f sd %.3f, |diff|>5 kW rows %d, >20 kW %d | max dE kW %.1f | corr(dE, cur*V) %.4f" % (
        sc.name, sc.dE[0], r[acts[1:]].mean(), r[acts[1:]].std(), (np.abs(r[acts[1:]]) > 5).sum(), (np.abs(r[acts[1:]]) > 20).sum(), dE[1:].max(),
        np.corrcoef(dE[1:][acts[1:]], (cur[1:] * 1.0)[acts[1:]])[0, 1]))
