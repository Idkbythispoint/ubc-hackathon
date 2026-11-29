"""What does the shield's power and resistance estimate get wrong, on the rows where it matters?"""
import sys, math, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None
def work(seed):
    global _track
    if _track is None: _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, kind="endgame", idx=seed)
    m = h.fresh()
    def ofn(i, v, sc=sc):
        ref_v = sc.speed[i] / 3.6
        vn = 0.75 * v + 0.25 * ref_v
        catch = min(12.0, 295.0 * vn * max(0.0, ref_v - vn) / 0.1 / 1000.0)
        return min(75.0, max(0.0, sc.pwr[i]) + 0.15 * catch), sc.rint[i], catch
    m.CONFIG["oracle_fn"] = ofn; m.CONFIG["oracle_mode"] = "probe"; m.CONFIG["probe_log"] = []
    fs.run(sc, _track, step_fn=m.step)
    return np.array(m.CONFIG["probe_log"])
if __name__ == "__main__":
    n = int(sys.argv[1])
    with Pool(24) as pool:
        L = pool.map(work, range(80000, 80000 + n), chunksize=2)
    A = np.vstack(L)
    cur, p_raw, kp, kf, risky, p_true, r, r_true, voc, p_s, soc = A[:, :11].T
    # rows near the cutoff with true values
    p_w = np.minimum(75.0, p_true + 1.8) * 1000
    disc = voc * voc - 4 * r_true * p_w
    v_true = np.where(disc > 0, voc - (voc - np.sqrt(np.maximum(disc, 0))) / 2, 0)
    near = (v_true < 392 + 25) & (p_true > 20)
    print("rows %d, near the cutoff (true V within 25 V) %d" % (len(A), near.sum()))
    k = np.maximum(kp, kf)
    for name, sel in [("near", near), ("near & not risky", near & (risky == 0)), ("near & risky", near & (risky == 1))]:
        q = p_true[sel] / (p_raw[sel] * k[sel])
        print("%-18s n %6d  true/(raw*k): mean %.4f sd %.4f  p50 %.4f p90 %.4f p99 %.4f p99.9 %.4f max %.4f" % (
            name, sel.sum(), q.mean(), q.std(), *np.percentile(q, [50, 90, 99, 99.9]), q.max()))
        q2 = p_true[sel] / (p_raw[sel] * kp[sel])
        print("%-18s          true/(raw*k_pow): mean %.4f sd %.4f p99 %.4f max %.4f" % ("", q2.mean(), q2.std(), np.percentile(q2, 99), q2.max()))
        rr = r_true[sel] / r[sel]
        print("%-18s          r_true/r_used: mean %.4f sd %.4f p50 %.4f p99 %.4f max %.4f" % ("", rr.mean(), rr.std(), *np.percentile(rr, [50, 99]), rr.max()))
    # dependence on current
    q = p_true / (p_raw * k)
    for lo, hi in [(60, 100), (100, 130), (130, 160), (160, 200), (200, 400)]:
        sel = near & (cur >= lo) & (cur < hi)
        if sel.sum() > 20:
            print("  cur %3d-%3d A n %6d ratio mean %.4f sd %.4f p99 %.4f" % (lo, hi, sel.sum(), q[sel].mean(), q[sel].std(), np.percentile(q[sel], 99)))
    np.save("probe_shield.npy", A)
