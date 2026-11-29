"""Probe: very short coast pulses at high power.  In the scorer the speed returns to the logged speed
at 25 % of the gap per tick for at most 1.8 kW, so short pulses may save a lot of energy for little time."""
import numpy as np
import fastsim as fs
track = fs.load_track(); pub = fs.load_public()
for di in (0, 4, 1):
    sc = pub[di]; n = sc.n
    thr = np.array(sc.thr); brk = np.array(sc.brk); pwr = np.array(sc.pwr)
    base = fs.baseline(sc, track)
    print(sc.name, "base soc %.1f" % base["norm_final_soc"])
    for pmin in (30, 45, 55):
        for on, off in ((1, 1), (1, 2), (1, 3), (2, 2), (3, 3), (5, 5), (10, 10), (1, 0)):
            elig = (thr > 5) & (brk <= 1) & (pwr >= pmin)
            ph = np.arange(n) % (on + off)
            cues = (elig & (ph < on)).astype(int)
            r = fs.score(sc, track, fs.run(sc, track, cues=cues.tolist()))
            print("   P>=%2d on%2d/off%2d: cue rows %5.1f%% | dt %+6.2f s gain %+6.2f %% minV %3.0f | pace %5.2f en %5.2f ch %4.2f f1 %4.2f = %6.2f %s" % (
                pmin, on, off, 100 * cues.mean(), r["dt"], r["soc"] - r["base_soc"], r["min_v"], r["pace"], r["energy"], r["chatter"], r["f1"], r["total"], r["fails"] or ""))
