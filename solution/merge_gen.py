"""merge_gen.py <n> <seed0> <kind|mix> '<json {name: cfg}>' <out.json> [workers]
     merge_gen.py sum <out1.json,out2.json,...>
Paired comparison on generated stints (fastsim, exact vs test.py), first variant = reference.
A cfg with "v2": true runs driver_mode_v2.py with the other keys as CONFIG overrides; any other cfg goes to
harness.fresh (empty = the submission team_submission.py).  Driver rules are checked on the scorer's clock
for every run (merge_lib.rules)."""
import sys, json, os
import numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
import merge_lib as ml
from paired_gen import low
_track = None


def work(args):
    global _track
    seed, kind, name, cfg = args
    cfg = dict(cfg)
    if _track is None:
        _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, kind=None if kind == "mix" else kind, idx=seed)
    if cfg.pop("v2", False):
        m = ml.fresh_v2(cfg); isv2 = True
    else:
        if "path" in cfg:
            cfg["path"] = os.path.join(ml.HERE, cfg["path"])
        m = h.fresh(**cfg); isv2 = False
    st = fs.run(sc, _track, step_fn=m.step, record=True)
    rec = st.pop("rec")
    r = fs.score(sc, _track, st)
    q = ml.rules(rec["cue"], rec["time"], sc.lap)
    dtr = np.diff(np.concatenate([[0.0], rec["time"]]))
    extra = dict(rules={k: v for k, v in q.items() if k != "short_rows_blocks"}, short=q["short_rows_blocks"], dt_row_min=float(dtr.min()),
                 max_p=float(st["max_p_kw"]), min_v_lap=int(sc.lap[int(np.argmin(rec["volt"]))]))
    if isv2:
        P = m._POLICY
        extra.update(viol=dict(P.viol), ncue=dict(P.n), prices=[x["p"] for x in P.log], lam0_lap=next((x["lap"] for x in P.log if x["lam"] < 0.5), None))
    return dict(seed=seed, name=name, kind=sc.kind, total=r["total"], base_soc=r["base_soc"], fails=list(r["fails"]),
                dt=r["dt"], min_v=r["min_v"], soc=r["soc"], pace=r["pace"], energy=r["energy"], chatter=r["chatter"],
                f1=r["f1"], events=r["events"], **extra)


def summarize(res, names):
    by = {nm: {r["seed"]: r for r in res if r["name"] == nm} for nm in names}
    b0 = by[names[0]]
    for nm in names:
        rr = list(by[nm].values())
        if not rr:
            continue
        fl = {}
        for r in rr:
            for g in r["fails"]:
                fl[g] = fl.get(g, 0) + 1
        lowc = [r for r in rr if b0[r["seed"]]["base_soc"] < 0]
        dt = np.array([r["dt"] for r in rr])
        print("%-8s n %d mean %.3f (low-charge n %d mean %.3f) | fail stints %d %s | minV %.2f minSoC %.2f | events %.1f | pace %.3f en %.3f ch %.3f f1 %.3f" % (
            nm, len(rr), np.mean([r["total"] for r in rr]), len(lowc), np.mean([r["total"] for r in lowc]) if lowc else float("nan"),
            sum(1 for r in rr if r["fails"]), fl, min(r["min_v"] for r in rr), min(r["soc"] for r in rr),
            np.mean([r["events"] for r in rr]), np.mean([r["pace"] for r in rr]), np.mean([r["energy"] for r in rr]),
            np.mean([r["chatter"] for r in rr]), np.mean([r["f1"] for r in rr])), flush=True)
        print("%-8s   dt q10/50/90/max %s | dt>3 %d dt>10 %d | minV<396 %d <400 %d | SoC<3 %d | max power %.2f" % (
            nm, np.round(np.percentile(dt, [10, 50, 90, 100]), 2), (dt > 3).sum(), (dt > 10).sum(),
            sum(r["min_v"] < 396 for r in rr), sum(r["min_v"] < 400 for r in rr), sum(r["soc"] < 3 for r in rr), max(r["max_p"] for r in rr)))
        q = [r["rules"] for r in rr]
        mb = [x["min_block_s"] for x in q if x["min_block_s"] is not None]; mg = [x["min_gap_s"] for x in q if x["min_gap_s"] is not None]
        print("%-8s   rules: max blocks/lap %d (mean %.2f) | shortest block %.3f s gap %.3f s | stints with block<0.5 %d gap<0.5 %d | laps>12 %d | end-cut blocks %d | min row dt %.4f" % (
            nm, max(x["max_bpl"] for x in q), np.mean([x["mean_bpl"] for x in q]), min(mb) if mb else -1, min(mg) if mg else -1,
            sum(x["n_short_block"] > 0 for x in q), sum(x["n_short_gap"] > 0 for x in q), sum(x.get("laps_over12", 0) for x in q),
            sum(bool(x["end_block"]) for x in q), min(r["dt_row_min"] for r in rr)))
        if "viol" in rr[0]:
            vs = {}; nc = {}
            for r in rr:
                for k, v in r["viol"].items():
                    vs[k] = vs.get(k, 0) + v
                for k, v in r["ncue"].items():
                    nc[k] = nc.get(k, 0) + v
            print("%-8s   protective rule breaks (policy count): %s on %d stints | cue rows by source %s | lam_e 0 stints %d" % (
                nm, vs, sum(1 for r in rr if sum(r["viol"].values()) > 0), nc, sum(1 for r in rr if r["lam0_lap"] is not None)))
    sel = [("ALL", lambda r: True), ("low-charge", lambda r: r["base_soc"] < 0), ("base>=0", lambda r: r["base_soc"] >= 0)]
    for nm in names[1:]:
        for lab, f in sel:
            ks = [k for k in b0 if k in by[nm] and f(b0[k])]
            if len(ks) < 2:
                continue
            d = np.array([by[nm][k]["total"] - b0[k]["total"] for k in ks])
            comp = " ".join("%s %+.3f" % (c, np.mean([by[nm][k][c] - b0[k][c] for k in ks])) for c in ("pace", "energy", "chatter", "f1", "dt", "events"))
            print("%-8s [%-10s n %4d]: %+.4f +- %.4f (worst %+.2f best %+.2f) | %s" % (
                nm, lab, len(ks), d.mean(), d.std(ddof=1) / len(d) ** 0.5, d.min(), d.max(), comp), flush=True)
        kinds = sorted({r["kind"] for r in b0.values()})
        print("%-8s by kind: %s" % (nm, " | ".join("%s n %d %+.3f" % (kd, sum(1 for k in b0 if b0[k]["kind"] == kd),
                                                                      np.mean([by[nm][k]["total"] - b0[k]["total"] for k in b0 if b0[k]["kind"] == kd and k in by[nm]])) for kd in kinds)))
        ks = sorted([k for k in b0 if k in by[nm]], key=lambda k: by[nm][k]["total"] - b0[k]["total"])[:6]
        print("%-8s worst stints: %s" % (nm, "; ".join("%d %s base %.1f: %.2f vs %.2f (dt %.2f, soc %.2f, en %.2f, fails %s)" % (
            k, b0[k]["kind"], b0[k]["base_soc"], by[nm][k]["total"], b0[k]["total"], by[nm][k]["dt"], by[nm][k]["soc"], by[nm][k]["energy"], by[nm][k]["fails"]) for k in ks)))
        both = [k for k in b0 if k in by[nm] and by[nm][k]["fails"] and not b0[k]["fails"]]
        print("%-8s fails where ref passes: %s" % (nm, [(k, by[nm][k]["fails"], round(by[nm][k]["min_v"], 2), round(by[nm][k]["soc"], 2)) for k in both]))


if __name__ == "__main__":
    if sys.argv[1] == "sum":
        res = []; names = None
        for fn in sys.argv[2].split(","):
            dd = json.load(open(fn)); res += dd["rows"]; names = names or list(dd["variants"])
            for k in dd["variants"]:
                if k not in names:
                    names.append(k)
        seen = {}; res = [seen.setdefault((r["name"], r["seed"]), r) for r in res if (r["name"], r["seed"]) not in seen]
        summarize(res, names); sys.exit(0)
    n = int(sys.argv[1]); s0 = int(sys.argv[2]); kind = sys.argv[3]; V = json.loads(sys.argv[4]); out = sys.argv[5]
    nw = min(6, int(sys.argv[6]) if len(sys.argv) > 6 else 5)
    jobs = [(s, kind, k, c) for s in range(s0, s0 + n) for k, c in V.items()]
    res = []
    with Pool(nw, initializer=low) as pool:
        for i, r in enumerate(pool.imap_unordered(work, jobs, chunksize=1)):
            res.append(r)
            if (i + 1) % 100 == 0:
                print("done %d / %d" % (i + 1, len(jobs)), flush=True)
    json.dump({"n": n, "seed0": s0, "kind": kind, "variants": V, "rows": res}, open(out, "w"))
    summarize(res, list(V))
