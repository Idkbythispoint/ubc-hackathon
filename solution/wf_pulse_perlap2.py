"""wf_pulse_perlap2.py <ds prefix> '<cfg json>' : per-lap TP / FP / seconds of a cfg against hindsight cues (wf_pulse_hind_cues_<ds>.npy)."""
import sys, json, numpy as np
import fastsim as fs, harness as h
track = fs.load_track(); dnb_t = np.array(track.dnb)
name = sys.argv[1]; cfg = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
sc = [s for s in fs.load_public() if s.name.startswith(name)][0]
m = h.fresh(**cfg); sp = fs.run(sc, track, step_fn=m.step, record=True)
hc = np.load("wf_pulse_hind_cues_%s.npy" % name)
sh = fs.run(sc, track, cues=list(hc), record=True); sb = fs.run(sc, track, cues=[0] * sc.n, record=True)
pc = sp["rec"]["cue"].astype(int)
ti = np.clip(np.round(np.nan_to_num(np.array(sc.lapd))).astype(int), 0, track.n - 1)
d = dnb_t[ti]; brk = np.array(sc.brk); lap = np.array(sc.lap)
win = (d >= 10) & (d <= 85) & (brk == 0)
tb = sb["rec"]["time"]; tp_ = sp["rec"]["time"]; th = sh["rec"]["time"]
print("lap | policy TP FP dt | hind TP FP dt")
tot = np.zeros(6)
for L in np.unique(lap):
    idx = np.flatnonzero(lap == L); a, b = idx[0], idx[-1]
    t0b = tb[a - 1] if a else 0.0; t0p = tp_[a - 1] if a else 0.0; t0h = th[a - 1] if a else 0.0
    row = [((pc[idx] == 1) & win[idx]).sum(), ((pc[idx] == 1) & ~win[idx]).sum(), (tp_[b] - t0p) - (tb[b] - t0b),
           ((hc[idx] == 1) & win[idx]).sum(), ((hc[idx] == 1) & ~win[idx]).sum(), (th[b] - t0h) - (tb[b] - t0b)]
    tot += row
    print("%3d | %4d %4d %+5.2f | %4d %4d %+5.2f" % (L, *row))
print("sum | %4d %4d %+5.2f | %4d %4d %+5.2f" % tuple(tot))
print("price log", [x[1] for x in m._POLICY.log])
