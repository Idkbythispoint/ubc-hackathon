"""pubtest.py '<json list of cfgs>' : public scores with internals, in parallel."""
import sys, json, time
import fastsim as fs, harness
from multiprocessing import Pool
W = [1, 1, 1.2, 1.2, 1.1]
def job(a):
    k, cfg = a
    track = fs.load_track(); sc = fs.load_public()[k]
    pol = harness.fresh(**cfg); st = fs.run(sc, track, step_fn=pol.step); r = fs.score(sc, track, st)
    pp = pol._POLICY
    info = "est g %.2f dt %.2f err %.3f rowrows %d row %s lamE %.0f proj %.1f ev %d | %s" % (
        pp.saved_kwh / 5.04 * 100, pp.dt_lost, pp.ref_err, pp.n_row, pp.row_mode, pp.lam_e, pp.proj_b or 0, pp.ev,
        " ".join("%.2g" % x[1] for x in pp.log))
    return sc.name, r, info
if __name__ == "__main__":
    cfgs = json.loads(sys.argv[1]) if len(sys.argv) > 1 else [{}]
    verbose = len(sys.argv) > 2
    with Pool(min(15, 5 * len(cfgs))) as pool:
        res = pool.map(job, [(k, c) for c in cfgs for k in range(5)], chunksize=1)
    for i, c in enumerate(cfgs):
        tot = 0; print(json.dumps(c))
        for k in range(5):
            name, r, info = res[i * 5 + k]; tot += r["total"] * W[k]
            print("   %s %.2f (dt%+.2f g%+.2f ev%d p%.1f e%.1f c%.1f f%.2f%s)%s" % (name[:3], r["total"], r["dt"], r["soc"] - r["base_soc"], r["events"], r["pace"], r["energy"], r["chatter"], r["f1"], " FAIL" if r["fails"] else "", ("  " + info) if verbose else ""))
        print("  W %.2f" % (tot / 5.5), flush=True)
