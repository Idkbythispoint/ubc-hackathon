"""Where do the lift-window false positives / false negatives of the policy come from?"""
import sys, numpy as np
import fastsim as fs, gen, harness as h
track = fs.load_track()
dnb_t = np.array(track.dnb)
def analyse(sc, name, **cfg):
    m = h.fresh(**cfg)
    st = fs.run(sc, track, step_fn=m.step, record=True)
    cue = st["rec"]["cue"].astype(int) if "rec" in st else None
    ti = np.clip(np.round(np.nan_to_num(np.array(sc.lapd))).astype(int), 0, track.n - 1)
    d = dnb_t[ti]; brk = np.array(sc.brk); thr = np.array(sc.thr)
    win = (d >= 10) & (d <= 85) & (brk == 0)
    tp = (cue == 1) & win; fp = (cue == 1) & ~win; fn = (cue == 0) & win
    cats = {"fp brake>0": fp & (brk > 0), "fp d<10 no brake": fp & (brk == 0) & (d < 10),
            "fp 85<d<=90": fp & (brk == 0) & (d > 85) & (d <= 90), "fp d>90": fp & (brk == 0) & (d > 90)}
    f1 = 2 * tp.sum() / max(1, 2 * tp.sum() + fp.sum() + fn.sum())
    r = fs.score(sc, track, st)
    print("%-10s total %.2f f1 %.3f | TP %d FP %d FN %d | %s | FN with thr<=5: %d | window rows %d" % (
        name, r["total"], f1, tp.sum(), fp.sum(), fn.sum(), " ".join("%s %d" % (k, v.sum()) for k, v in cats.items()),
        (fn & (thr <= 5)).sum(), win.sum()))
if __name__ == "__main__":
    pub = fs.load_public()
    print([type(x) for x in pub][:1])
    for item in pub:
        sc = item[0] if isinstance(item, tuple) else item
        analyse(sc, getattr(sc, "name", "?"))
