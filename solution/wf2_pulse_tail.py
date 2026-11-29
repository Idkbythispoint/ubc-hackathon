"""wf2_pulse_tail.py <spec> [cfg json] [path]: where the lift-window FPs of the pulse policy sit, and what cutting the
no-effect tail of each lit run would be worth.  spec: ds2,ds4 (public prefixes) or scan:<json>:<n> (first n seeds with
never-cue finish > 27 % from a wf2_pulse_scan file).  A lit run's tail = rows after its last acting row (acting: thr > 5
and brk <= 1); every tail row is no-effect, so cutting it changes only F1 and chatter (physics identical; checked).
Replays (exact, via fs.run(cues=...)):
  base      the policy's cues
  hind      each tail cut at its best prefix in hindsight (linear F1 weights from the base counts, 2 passes)
  brk       each tail cut at its first row with brake > 0
  nonwin    each tail cut at its first non-window row
  allbrk    every lit row with brake > 0 switched off (upper bound, may add switches)"""
import sys, json, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None
def get_sc(a):
    if a.startswith("ds"):
        return [s for s in fs.load_public() if s.name.startswith(a)][0]
    s = int(a); return gen.random_scenario(np.random.default_rng(s), _track, idx=s)
def work(args):
    global _track
    spec, cfg, path = args
    if _track is None: _track = fs.load_track()
    tr = _track
    sc = get_sc(spec)
    m = h.fresh(path=path, **cfg)
    reasons = []
    def stp(t, k):
        o = m.step(t, k); reasons.append(o.get("cue_reason", "")); return o
    st = fs.run(sc, tr, step_fn=stp, record=True)
    base = fs.baseline(sc, tr)
    r0 = fs.score(sc, tr, st, base=base)
    P = m._POLICY
    cue = st["rec"]["cue"].astype(int)
    ti = np.clip(np.round(np.nan_to_num(np.array(sc.lapd))).astype(int), 0, tr.n - 1)
    d = np.array(tr.dnb)[ti]; brk = np.array(sc.brk); thr = np.array(sc.thr)
    win = (d >= 10) & (d <= 85) & (brk == 0)
    acts = (thr > 5) & (brk <= 1)
    edges = np.flatnonzero(np.diff(np.r_[0, cue, 0])); runs = list(zip(edges[::2], edges[1::2]))
    tails = []
    stats = {"runs": len(runs), "tail_rows": 0, "tail_tp": 0, "tail_fp": 0, "tail_fp_brk": 0, "fp_brk_all": int((cue & (brk > 0)).sum()),
             "runs_lift": 0, "runs_derate": 0}
    for a, b in runs:
        ia = np.flatnonzero(acts[a:b])
        t0 = a + (ia[-1] + 1 if len(ia) else 0)
        rs = set(reasons[a:b])
        if "derate" in rs: stats["runs_derate"] += 1
        if "lift" in rs: stats["runs_lift"] += 1
        tails.append((t0, b))
        stats["tail_rows"] += b - t0
        stats["tail_tp"] += int(win[t0:b].sum()); stats["tail_fp"] += int((~win[t0:b]).sum()); stats["tail_fp_brk"] += int((brk[t0:b] > 0).sum())
    W = int(win.sum())
    def rescore(c):
        s2 = fs.run(sc, tr, cues=list(c))
        r = fs.score(sc, tr, s2, base=base)
        return r, s2
    out = {"spec": spec, "kind": getattr(sc, "kind", "pub"), "row": bool(P.n_row > 0), "base": r0["total"], "f1": r0["f1"], "dt": r0["dt"],
           "ev": r0["events"], **stats}
    # hindsight cut
    tp, fp = int((cue & win).sum()), int((cue & ~win).sum())
    c = cue.copy()
    for _ in range(2):
        D = tp + W + fp
        wtp, wfp = 2.0 * (W + fp) / D ** 2, 2.0 * tp / D ** 2
        c = cue.copy()
        for t0, b in tails:
            vals = np.where(win[t0:b], wtp, -wfp)
            cs = np.r_[0.0, np.cumsum(vals)]
            k = int(np.argmax(cs))
            c[t0 + k:b] = 0
        tp, fp = int((c & win).sum()), int((c & ~win).sum())
    rh, sh = rescore(c)
    cb = cue.copy()
    for t0, b in tails:
        jj = np.flatnonzero(brk[t0:b] > 0)
        if len(jj): cb[t0 + jj[0]:b] = 0
    rb, sb = rescore(cb)
    cn = cue.copy()
    for t0, b in tails:
        jj = np.flatnonzero(~win[t0:b])
        if len(jj): cn[t0 + jj[0]:b] = 0
    rn, sn = rescore(cn)
    ca = cue.copy(); ca[brk > 0] = 0
    ra, sa = rescore(ca)
    for nm, r, s2 in (("hind", rh, sh), ("brk", rb, sb), ("nonwin", rn, sn), ("allbrk", ra, sa)):
        out[nm] = r["total"]; out[nm + "_f1"] = r["f1"]; out[nm + "_ev"] = r["events"]; out[nm + "_dt"] = r["dt"]
    return out
if __name__ == "__main__":
    spec = sys.argv[1]; cfg = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}; path = sys.argv[3] if len(sys.argv) > 3 else None
    if spec.startswith("scan:"):
        _, fn, n = spec.split(":")
        seeds = [str(r[0]) for r in json.load(open(fn)) if r[2] > 27][: int(n)]
    else:
        seeds = spec.split(",")
    with Pool(24) as pool:
        res = pool.map(work, [(s, cfg, path) for s in seeds], chunksize=1)
    for o in res[:12]:
        print(json.dumps({k: (round(float(v), 3) if isinstance(v, (float, np.floating)) else v) for k, v in o.items()}, default=int))
    for grp, f in (("pulse-only", lambda o: not o["row"]), ("row-used", lambda o: o["row"])):
        R = [o for o in res if f(o)]
        if not R: continue
        print("%s n %d: base %.3f" % (grp, len(R), np.mean([o["base"] for o in R])), end="")
        for nm in ("hind", "brk", "nonwin", "allbrk"):
            dd = np.array([o[nm] - o["base"] for o in R])
            print(" | %s %+.3f +- %.3f (ev %+.2f, max dt diff %.4f)" % (nm, dd.mean(), dd.std(ddof=1) / max(1, len(dd) - 1) ** 0.5 if len(dd) > 1 else 0,
                  np.mean([o[nm + "_ev"] - o["ev"] for o in R]), max(abs(o[nm + "_dt"] - o["dt"]) for o in R)), end="")
        print()
        print("   means: tail rows %.0f tail TP %.0f tail FP %.0f (brk>0 %.0f) | FP brk>0 lit total %.0f | runs %.0f lift-runs %.0f derate-runs %.0f" % tuple(
            np.mean([o[k] for o in R]) for k in ("tail_rows", "tail_tp", "tail_fp", "tail_fp_brk", "fp_brk_all", "runs", "runs_lift", "runs_derate")))
