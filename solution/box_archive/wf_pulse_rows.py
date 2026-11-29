"""wf_pulse_rows.py <ds prefix|seed> [cfg json] [path]: per-row breakdown of the cue by reason and lift-window class."""
import sys, json, numpy as np
import fastsim as fs, gen, harness as h
track = fs.load_track(); dnb_t = np.array(track.dnb)
def get_sc(a):
    if a.startswith("ds"):
        return [s for s in fs.load_public() if s.name.startswith(a)][0]
    s = int(a); return gen.random_scenario(np.random.default_rng(s), track, idx=s)
def analyse(sc, cfg, path=None, quiet=False):
    m = h.fresh(path=path, **cfg); reasons = []
    def stp(t, k):
        o = m.step(t, k); reasons.append(o.get("cue_reason", "")); return o
    st = fs.run(sc, track, step_fn=stp, record=True); r = fs.score(sc, track, st)
    cue = st["rec"]["cue"].astype(int)
    ti = np.clip(np.round(np.nan_to_num(np.array(sc.lapd))).astype(int), 0, track.n - 1)
    d = dnb_t[ti]; brk = np.array(sc.brk); thr = np.array(sc.thr)
    win = (d >= 10) & (d <= 85) & (brk == 0)
    R = np.array(reasons)
    out = {"total": r["total"], "f1": r["f1"], "dt": r["dt"], "ev": r["events"], "pace": r["pace"], "ch": r["chatter"]}
    if not quiet:
        print("%s total %.2f pace %.2f ch %.2f f1 %.3f dt %+.2f ev %d minV %.1f soc %.1f->%.1f" % (sc.name, r["total"], r["pace"], r["chatter"], r["f1"], r["dt"], r["events"], r["min_v"], r["base_soc"], r["soc"]))
        for rs in ("lift", "hold", "derate", "row", "limp"):
            s = (R == rs) & (cue == 1)
            if s.sum() == 0: continue
            print("  %-6s rows %5d TP %5d (free %5d paid %5d) FP brk>1 %4d brk(0,1] %4d d<10 %4d d>85 %4d" % (
                rs, s.sum(), (s & win).sum(), (s & win & (thr <= 5)).sum(), (s & win & (thr > 5)).sum(),
                (s & (brk > 1)).sum(), (s & (brk > 0) & (brk <= 1)).sum(), (s & ~win & (brk == 0) & (d < 10)).sum(), (s & ~win & (brk == 0) & (d > 85)).sum()))
        fn = win & (cue == 0)
        print("  FN %d (free %d paid %d)" % (fn.sum(), (fn & (thr <= 5)).sum(), (fn & (thr > 5)).sum()))
    return out, st, R
if __name__ == "__main__":
    cfg = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
    path = sys.argv[3] if len(sys.argv) > 3 else None
    analyse(get_sc(sys.argv[1]), cfg, path)
