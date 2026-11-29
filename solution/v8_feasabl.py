"""v7_feasabl.py <seed0> <n>: ablation of cand_v7 on the HID-like families of wf2_conform_feasoff (off: counter from 1.113 kWh; nooff: counter from 0)."""
import os, sys, json, numpy as np
from multiprocessing import Pool
import fastsim as fs, harness as h
import wf2_conform_feasoff as fo
HERE = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(HERE, "cand_v7.py")
C8 = os.path.join(HERE, "cand_v8.py")
V = {"base": {}, "full": {"path": C}, "p25": {"path": C, "row_pmin": 2.5}, "p24": {"path": C, "row_pmin": 2.4}, "noR": {"path": C, "row_loss": 0, "row_pmin": 2.5},
     "v8": {"path": C8}, "v8p25": {"path": C8, "row_pmin": 2.5}, "v8noR": {"path": C8, "row_loss": 0, "row_pmin": 2.5}}
def work(args):
    seed, fam = args
    if fo._track is None: fo._track = fs.load_track()
    s, e_end, f = fo.make(seed, fam)
    base = fs.baseline(s, fo._track)
    out = {"seed": seed, "fam": fam, "kind": s.kind}
    for name, cfg in V.items():
        m = h.fresh(**cfg)
        r = fs.score(s, fo._track, fs.run(s, fo._track, step_fn=m.step), base=base)
        out[name] = (r["total"], ",".join(r["fails"]), r["min_v"], r["soc"], r["dt"])
    return out
if __name__ == "__main__":
    s0, n = int(sys.argv[1]), int(sys.argv[2])
    with Pool(20) as pool:
        res = pool.map(work, [(s, fam) for s in range(s0, s0 + n) for fam in ("off", "nooff")], chunksize=4)
    json.dump(res, open("v8_feasabl_%d_%d.json" % (s0, n), "w"))
    for fam in ("off", "nooff"):
        rr = [r for r in res if r["fam"] == fam]
        b = np.array([r["base"][0] for r in rr])
        for name in V:
            a = np.array([r[name][0] for r in rr]); d = a - b
            print("%-6s %-5s n %d mean %.3f fails %d lowest V %.1f lowest SoC %.2f mean dt %.2f | minus base %+.3f +- %.3f (differ %d, worst %+.2f)" % (
                fam, name, len(rr), a.mean(), sum(1 for r in rr if r[name][1]), min(r[name][2] for r in rr), min(r[name][3] for r in rr),
                np.mean([r[name][4] for r in rr]), d.mean(), d.std(ddof=1) / len(d) ** 0.5, int((np.abs(d) > 0.01).sum()), d.min()), flush=True)
        for x, y in (("full", "p25"), ("full", "p24"), ("full", "noR"), ("p25", "noR"), ("v8", "full"), ("v8p25", "p25"), ("v8noR", "noR"), ("v8", "v8noR"), ("v8p25", "v8noR")):
            d = np.array([r[x][0] for r in rr]) - np.array([r[y][0] for r in rr])
            print("%-6s %-5s minus %-5s %+.3f +- %.3f (differ %d, worst %+.2f best %+.2f)" % (fam, x, y, d.mean(), d.std(ddof=1) / len(d) ** 0.5, int((np.abs(d) > 0.01).sum()), d.min(), d.max()), flush=True)
        for kind in ("single", "composite", "endgame"):
            k = [r for r in rr if r["kind"] == kind]
            if k: print("   %-9s n %d " % (kind, len(k)) + " ".join("%s %.2f" % (nm, np.mean([r[nm][0] for r in k])) for nm in V), flush=True)
