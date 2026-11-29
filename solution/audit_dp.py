"""audit_dp.py <ds prefix> '<json prices>' '<json switch costs>' [workers] - hindsight on pulse stints (energy scores
nothing there): row values = linearised F1 credit (all rows) - price * seconds lost (acting rows, from the strategy's
own _rowval as recorded by hind_blocks2.record), cue chosen by hind_blocks3.viterbi_exact with the scorer's own switch
rule (first two switches per approach free, each further one costs c points; rows beyond 90 m free).  Pass 2/3 replay
the plan and re-record the row values at the speeds it gives.  Exact score via fastsim (= test.py)."""
import sys, json, numpy as np
from multiprocessing import Pool
import fastsim as fs
import hind_blocks2 as hb
from hind_blocks3 import viterbi_exact
NAMES = {"ds2": "ds2_lift_coast", "ds4": "ds4_noisy_ir", "ds1": "ds1_unmanaged", "ds5": "ds5_time_optimal", "ds3": "ds3_hard_push"}
def job(a):
    pre, p, c = a; name = NAMES[pre]
    track = fs.load_track(); sc = [s for s in fs.load_public() if s.name == name][0]; base = fs.baseline(sc, track)
    lapd = np.nan_to_num(np.array(sc.lapd)); ti = np.clip(np.round(lapd).astype(int), 0, track.n - 1); d = np.array(track.dnb)[ti]
    brk = np.array(sc.brk); win = (d >= 10) & (d <= 85) & (brk == 0); far = d > 90.0; W = win.sum()
    rec = hb.record(name); out = []; tp, fp = 1860, 804
    for it in (1, 2, 3):
        D = tp + fp + W; A = 14.0 * (fp + W) / D ** 2; B = 14.0 * tp / D ** 2
        val = np.where(win, A, -B) - np.where(rec[:, 0] > 0, p * rec[:, 2], 0.0)
        cue = viterbi_exact(val, c, far).astype(int)
        r = fs.score(sc, track, fs.run(sc, track, cues=cue), base=base)
        tp, fp = int(((cue == 1) & win).sum()), int(((cue == 1) & ~win).sum())
        out.append((pre, p, c, it, r["total"], r["pace"], r["chatter"], r["f1"], r["events"], r["dt"], tp, fp))
        np.save("runs_local/audit_dp_%s_p%.3f_c%.3f_it%d.npy" % (pre, p, c, it), cue)
        if it < 3:
            rec = hb.record(name, forced=cue)
    return out
if __name__ == "__main__":
    pre = sys.argv[1]; PS = json.loads(sys.argv[2]); CS = json.loads(sys.argv[3]); nw = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    with Pool(nw) as pool:
        res = [x for r in pool.map(job, [(pre, p, c) for c in CS for p in PS], chunksize=1) for x in r]
    for x in sorted(res, key=lambda x: (x[2], x[1], x[3])):
        print("%s p %.3f c %.3f pass %d: total %.2f pace %.2f ch %.2f f1 %.3f events %d dt %+.2f TP %d FP %d" % x)
