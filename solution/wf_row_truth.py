"""wf_row_truth.py <which> [path]: row value model (_rowval) against the simulator's truth.

which: ds1 | ds5 | ds3 | gen:<kind>:<seed>  (several comma-separated)
For every row where the cue acts (thr > 5, brake <= 1) while the policy is in row mode, the policy's
prediction (save %, loss s) is recorded; the truth is the exact marginal effect of flipping that one
row's cue with all other cues held fixed, simulated row by row until the next brake row (> 1 %), after
which both runs are identical apart from SoC.  Prints error breakdowns and writes wf_row_truth_<tag>.npz.
"""
import sys, math, numpy as np
import fastsim as fs, gen, harness as h

TRACK = fs.load_track()
ZERO_AFTER = True   # later cues zeroed in both branches: the marginal that _rowval models; lit rows telescope to the stint dt


def fwd(sc, i0, v0, cues, flip):
    """Time and energy of rows i0.. until (and including) the first brake row after i0, starting at speed v0."""
    v = v0
    t = 0.0
    e = 0.0
    f_roll = fs.CRR * fs.VEH_MASS_KG * fs.G
    n = sc.n
    i = i0
    rows = 0
    while i < n:
        ld = sc.lapd[i]
        ti = min(TRACK.n - 1, max(0, int(round(ld))))
        if i == i0:
            cue = cues[i] ^ (1 if flip else 0)
        else:
            cue = 0 if ZERO_AFTER else cues[i]
        b = sc.brk[i]
        ref_v = sc.speed[i] / 3.6
        if b > 1.0:
            v = ref_v
            de = 0.0
        elif cue and sc.thr[i] > 5.0:
            a_c = -(0.5 * fs.RHO_AIR * fs.CDA * v * v + f_roll + fs.VEH_MASS_KG * fs.G * (TRACK.grade[ti] / 100.0)) / fs.VEH_MASS_KG
            v = max(1.0, v + a_c * fs.DT_S)
            de = 0.15 * fs.DT_S / 3600.0
        else:
            v = 0.75 * v + 0.25 * ref_v
            d = max(0.0, ref_v - v)
            catch = min(12.0, fs.VEH_MASS_KG * v * d / fs.DT_S / 1000.0)
            de = sc.dE[i] + 0.15 * catch * fs.DT_S / 3600.0
        ratio = min(1.10, max(0.75, v / max(1.0, ref_v)))
        t += fs.DT_S / ratio
        e += de
        rows += 1
        if b > 1.0 or rows > 400:
            break
        i += 1
    return t, e, rows


def analyse(sc, path=None, tag="x", cfg=None):
    m = h.fresh(path=path, **(cfg or {}))
    P = m.Policy
    orig = P._rowval
    calls = []

    def wrap(vv, ref_now, p_ref, grade, d_b, scale, pack):
        r = orig(vv, ref_now, p_ref, grade, d_b, scale, pack)
        calls.append((vv, ref_now, p_ref, grade, -1.0 if d_b is None else d_b, scale, pack) + tuple(r))
        return r
    P._rowval = staticmethod(wrap)
    pol = m._POLICY
    ticks = []

    def stepf(tel, trk):
        calls.clear()
        out = m.step(tel, trk)
        c = calls[-1] if calls else None
        ticks.append((c, bool(pol.row_mode and pol.ref_err < m.CONFIG["row_trust"]), pol.row_price, pol.row_energy,
                      pol.row_w, out.get("cue_reason", "")))
        return out
    st = fs.run(sc, TRACK, step_fn=stepf, record=True)
    r = fs.score(sc, TRACK, st)
    cues = [int(x) for x in st["rec"]["cue"]]
    vrec = st["rec"]["v"]
    scale = fs.TOTAL_LAPS / float(sc.logged_laps)
    out = []
    for i in range(sc.n):
        c, rowok, price, ren, roww, reason = ticks[i]
        if c is None:
            continue
        if not (sc.thr[i] > 5.0 and sc.brk[i] <= 1.0):
            continue
        v0 = vrec[i - 1] if i > 0 else sc.speed[0] / 3.6
        t0, e0, k = fwd(sc, i, v0, cues, False)
        t1, e1, _ = fwd(sc, i, v0, cues, True)
        cue = cues[i]
        # truth: value of cue=1 against cue=0 on this row
        sgn = 1.0 if cue else -1.0
        dt_true = sgn * (t1 - t0) * -1.0   # time(cue on) - time(cue off)
        de_true = sgn * (e1 - e0)          # energy(cue off) - energy(cue on)  (saving)
        if cue:
            dt_true = (t0 - t1) * scale
            de_true = (e1 - e0) / fs.PACK_CAPACITY_KWH * 100.0 * scale
        else:
            dt_true = (t1 - t0) * scale
            de_true = (e0 - e1) / fs.PACK_CAPACITY_KWH * 100.0 * scale
        vv, ref_now, p_ref, grade, d_b, sc_, pack, save, loss, vc, vd = c
        # true rows until the brake row (from this row)
        p_true = sc.dE[i] * 3600.0 / fs.DT_S
        out.append((i, cue, save, loss, de_true, dt_true, k, d_b / max(1.0, vv) / 0.1 if d_b >= 0 else -1, vv, ref_now,
                    v0, sc.speed[i] / 3.6, p_ref, p_true, sc.brk[i], price, 1.0 if ren else 0.0, roww,
                    1.0 if reason == "derate" else 0.0, sc.lap[i], grade, 1.0 if rowok else 0.0))
    A = np.array(out)
    np.savez("wf_row_truth_%s.npz" % tag, A=A)
    return r, A


def report(name, r, A):
    print("== %s total %.2f dt %+.2f gain %.2f soc %.2f (pace %.2f en %.2f f1 %.2f) rows %d" % (
        name, r["total"], r["dt"], r["soc"] - r["base_soc"], r["soc"], r["pace"], r["energy"], r["f1"], len(A)))
    print("  telescoping check: all lit acts rows sum true dt %+.3f (stint dt %+.3f), true save %+.3f (stint gain %+.3f); row-mode lit rows dt %+.3f" % (
        A[A[:, 1] > 0.5, 5].sum(), r["dt"], A[A[:, 1] > 0.5, 4].sum(), r["soc"] - r["base_soc"], A[(A[:, 1] > 0.5) & (A[:, 21] > 0.5), 5].sum()))
    A = A[A[:, 21] > 0.5]
    cue = A[:, 1]; save = A[:, 2]; loss = A[:, 3]; de = A[:, 4]; dt = A[:, 5]
    k = A[:, 6]; kp = A[:, 7]
    on = cue > 0.5
    for lab, msk in (("cue on", on), ("cue off", ~on)):
        print("  %-8s n %5d  pred save %.3f true %.3f | pred loss %.3f true %.3f (sum over rows)" % (
            lab, msk.sum(), save[msk].sum(), de[msk].sum(), loss[msk].sum(), dt[msk].sum()))
    # error decomposition on cue-on rows
    print("  on rows: save err mean %+.5f  (p_ref err part %+.5f) ; loss err mean %+.5f" % (
        (save - de)[on].mean(), ((A[:, 12] - A[:, 13]) * 0.1 / 3600 / 5.04 * 100)[on].mean(), (loss - dt)[on].mean()))
    # by true rows to brake
    for lo, hi in ((0, 3), (3, 8), (8, 15), (15, 30), (30, 60), (60, 999)):
        msk = (k >= lo) & (k < hi)
        if msk.sum() < 5:
            continue
        print("   k %3d-%3d n %5d on %4.2f | save p %.4f t %.4f | loss p %.4f t %.4f | kpred %.1f" % (
            lo, hi, msk.sum(), on[msk].mean(), save[msk].mean(), de[msk].mean(), loss[msk].mean(), dt[msk].mean(),
            np.median(kp[msk])))
    # decision errors at the row's own price
    price = A[:, 15]
    ren = A[:, 16]
    val_p = np.where(ren > 0.5, save, 0) - price * loss
    val_t = np.where(ren > 0.5, de, 0) - price * dt
    flipwrong = (np.sign(val_p) != np.sign(val_t))
    print("  decision sign differs on %d of %d rows (%.1f %%); value lost by wrong sign %.3f %%-equiv" % (
        flipwrong.sum(), len(A), 100 * flipwrong.mean(), np.abs(val_t[flipwrong]).sum()))
    pb = A[:, 14]
    msk = pb > 0
    if msk.sum():
        print("  rows with 0<brk<=1: n %d, pred loss %.4f true %.4f, pred save %.4f true %.4f" % (
            msk.sum(), loss[msk].mean(), dt[msk].mean(), save[msk].mean(), de[msk].mean()))
    # ratio clamp: v0/ref
    rat = A[:, 10] / np.maximum(1.0, A[:, 11])
    for lo, hi in ((0, 0.75), (0.75, 0.9), (0.9, 0.97), (0.97, 1.0), (1.0, 1.05), (1.05, 1.1), (1.1, 9)):
        msk = (rat >= lo) & (rat < hi)
        if msk.sum() < 5:
            continue
        print("   v/ref %.2f-%.2f n %5d on %.2f | loss p %.4f t %.4f | save p %.4f t %.4f" % (
            lo, hi, msk.sum(), on[msk].mean(), loss[msk].mean(), dt[msk].mean(), save[msk].mean(), de[msk].mean()))


if __name__ == "__main__":
    which = sys.argv[1].split(",")
    path = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] != "-" else None
    pub = {s.name[:3]: s for s in fs.load_public()}
    for w in which:
        if w.startswith("gen"):
            _, kind, seed = w.split(":")
            sc = gen.random_scenario(np.random.default_rng(int(seed)), TRACK, kind=kind, idx=int(seed))
        else:
            sc = pub[w]
        r, A = analyse(sc, path, tag=w.replace(":", "_"))
        report(w, r, A)
