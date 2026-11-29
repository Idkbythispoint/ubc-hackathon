"""wf_verify_row1_split.py <n> <seed0> <kinds comma> [out.json]
Unchanged policy only.  Per stint: score parts, scorer dt vs the policy's own dt_lost, derate ticks,
and the seconds / % SoC booked on laps WITH derate ticks vs laps without (per-lap deltas of the policy's
dt_lost / saved_kwh, scaled to 22 laps).  Also 'dt_pre': dt booked on laps with no derate ticks."""
import sys, json, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_T = None


def work(a):
    global _T
    seed, kind = a
    if _T is None:
        _T = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _T, kind=kind, idx=seed)
    m = h.fresh()
    P = m._POLICY
    st = {}
    laps = []

    def close():
        if "dt" in st:
            sc_ = 22.0 / P.total_laps
            laps.append(((P.dt_lost - st["dt"]) * sc_, (P.saved_kwh - st["s"]) / 5.04 * 100 * sc_, P.n_derate - st["der"],
                         bool(st["row"])))

    def stepf(tel, trk):
        lap0 = P.lap
        out = m.step(tel, trk)
        if P.lap != lap0:
            close()
            st.update(dt=P.dt_lost, s=P.saved_kwh, der=P.n_derate, row=P.row_mode)
        return out

    stt = fs.run(sc, _T, step_fn=stepf)
    close()
    r = fs.score(sc, _T, stt)
    L = np.array(laps)
    der = L[:, 2] > 0
    scale = 22.0 / P.total_laps
    return dict(seed=seed, kind=kind, total=r["total"], pace=r["pace"], energy=r["energy"], f1=r["f1"], ch=r["chatter"],
                fails=bool(r["fails"]), dt=r["dt"], dt_pol=P.dt_lost * scale, min_v=r["min_v"], soc=r["soc"],
                gain=r["soc"] - r["base_soc"], n_row=P.n_row, n_der=P.n_derate, n_der_laps=int(der.sum()),
                dt_der=float(L[der, 0].sum()), dt_pre=float(L[~der, 0].sum()), s_der=float(L[der, 1].sum()),
                s_pre=float(L[~der, 1].sum()))


if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2]); kinds = sys.argv[3].split(",")
    outp = sys.argv[4] if len(sys.argv) > 4 else None
    jobs = [(s0 + ki * n + i, k) for ki, k in enumerate(kinds) for i in range(n)]
    with Pool(8) as pool:
        R = pool.map(work, jobs, chunksize=1)
    if outp:
        json.dump(R, open(outp, "w"))
    dd = np.array([r["dt"] - r["dt_pol"] for r in R])
    print("stints %d | scorer dt - policy dt_lost: mean %+.3f, max |.| %.3f" % (len(R), dd.mean(), np.abs(dd).max()))
    B = [r for r in R if r["n_row"] > 500]
    print("row stints %d; fails %d; minV %.1f; minSoC %.2f" % (len(B), sum(r["fails"] for r in R), min(r["min_v"] for r in R),
                                                             min(r["soc"] for r in R)))
    groups = (("dt>3 & en full", lambda r: r["dt"] > 3 and r["energy"] >= 24.99),
              ("dt>3 & en<25", lambda r: r["dt"] > 3 and r["energy"] < 24.99),
              ("dt<=3 & full", lambda r: r["dt"] <= 3 and r["energy"] >= 24.99),
              ("dt<=3 & en<25", lambda r: r["dt"] <= 3 and r["energy"] < 24.99))
    for lab, f in groups:
        S = [r for r in B if f(r)]
        if not S:
            print("%-16s n 0" % lab); continue
        k = ("total", "pace", "energy", "f1", "dt", "gain", "n_der", "n_der_laps", "dt_der", "dt_pre", "s_der", "s_pre")
        A = np.array([[r[x] for x in k] for r in S]).mean(0)
        print("%-16s n %3d " % (lab, len(S)) + " ".join("%s %.2f" % (x, v) for x, v in zip(k, A)))
        # how many of them would be within 3 s on the no-derate laps alone
        print("      of which dt_pre <= 3 (would be in budget without derate-lap seconds): %d" % sum(r["dt_pre"] <= 3 for r in S))
    for lab, key in (("pace", "pace"), ("energy", "energy"), ("f1", "f1"), ("chatter", "ch")):
        full = {"pace": 45, "energy": 25, "f1": 7, "chatter": 8}[lab]
        print("row-stint points lost to %-8s %.1f (%.2f per row stint)" % (lab, sum(full - r[key] for r in B), np.mean([full - r[key] for r in B])))
    S = [r for r in B if r["dt"] > 3 and r["energy"] >= 24.99]
    print("pace points lost in the dt>3 & full block: %.1f" % sum(45 - r["pace"] for r in S))
