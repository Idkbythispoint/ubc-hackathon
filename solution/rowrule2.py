"""Oracle row rule with brake horizon, hysteresis, hold and per-stretch pulse budget (hindsight).
usage: rowrule2.py  (edit grids below)"""
import sys, math, numpy as np
import fastsim as fs, team_submission as ts
track = fs.load_track(); pub = fs.load_public()
M, G = 295.0, 9.81
RHO, CDA, CRR = ts.RHO, ts.CDA, ts.CRR
M = fs.VEH_MASS_KG
PCT_KJ = fs.PACK_CAPACITY_KWH * 36.0   # kJ per % SoC

def prep(sc):
    n = sc.n
    K = np.zeros(n, dtype=int); k = 10**6
    for i in range(n - 1, -1, -1):
        if sc.brk[i] > 1: k = 0
        else: k += 1
        K[i] = k           # rows until the next brake row (0 on a brake row)
    ti = np.clip(np.round(np.nan_to_num(sc.lapd)).astype(int), 0, track.n - 1)
    dnb = np.asarray(track.dnb)[ti]
    # stretch id: contiguous dnb<=90
    sid = np.zeros(n, dtype=int); s = 0
    for i in range(n):
        if dnb[i] > 90: s += 1; sid[i] = -1
        else: sid[i] = s
    sc._K, sc._dnb, sc._sid = K, dnb, sid
    return sc

def make(sc, price, off=0.0, on=0.0, allowed=None, horizon=True, log=None, hold=True, scale=1.0):
    st = {"i": 0, "prev": 0}
    K, dnb = sc._K, sc._dnb
    def step(tel, trk):
        i = st["i"]; st["i"] += 1
        thr, brk = sc.thr[i], sc.brk[i]
        if allowed is not None and not allowed[i]:
            st["prev"] = 0; return {"lift_cue": 0}
        if not (thr > 5 and brk <= 1):
            out = 1 if (hold and st["prev"] and dnb[i] <= 90) else 0
            if allowed is not None: out = 1
            st["prev"] = out
            if log is not None: log.append((i, out, 0.0))
            return {"lift_cue": out}
        v = tel["speed_kmh"] / 3.6; ref = sc.speed[i] / 3.6; p = max(0.0, sc.pwr[i])
        a_c = -(0.5 * RHO * CDA * v * v + CRR * M * G + M * G * trk["grade_pct"] / 100.0) / M
        vd = 0.75 * v + 0.25 * ref; vc = max(1.0, v + a_c * 0.1)
        catch = min(12.0, M * vd * max(0.0, ref - vd) / 0.1 / 1000.0)
        g = vd - vc
        k = K[i] if horizon else 10**6
        geo = (1 - 0.75 ** k) / 0.25 if k < 60 else 4.0
        loss_s = (g * 0.1 / max(1.0, ref)) * geo
        save = (p + 0.15 * catch - 0.15) * 0.1 / PCT_KJ * scale
        val = save - price * loss_s
        if allowed is not None: out = 1
        else: out = 1 if (val > on or (st["prev"] and val > -off)) else 0
        st["prev"] = out
        if log is not None: log.append((i, out, val))
        return {"lift_cue": out}
    return step

def run(sc, price, pmax=None, **kw):
    """pmax: max pulses per stretch (hindsight top by value). None = unlimited."""
    log = []
    scale = fs.TOTAL_LAPS / float(sc.logged_laps)
    st = fs.run(sc, track, step_fn=make(sc, price, log=log, scale=scale, **kw))
    if pmax is None: return fs.score(sc, track, st)
    cue = np.zeros(sc.n, dtype=int); val = np.zeros(sc.n)
    for i, o, v in log: cue[i] = o; val[i] = v
    # pulses
    allowed = np.zeros(sc.n, dtype=bool); pulses = {}
    i = 0
    while i < sc.n:
        if cue[i]:
            j = i
            while j < sc.n and cue[j]: j += 1
            s = sc._sid[i] if sc._sid[i] >= 0 else (sc._sid[j - 1] if sc._sid[j - 1] >= 0 else -1)
            if (sc._sid[i:j] < 0).all(): allowed[i:j] = True          # entirely outside approach: free
            else:
                s = sc._sid[i:j][sc._sid[i:j] >= 0][0]
                pulses.setdefault(s, []).append((val[i:j].sum(), i, j))
            i = j
        else: i += 1
    for s, lst in pulses.items():
        lst.sort(reverse=True)
        for v, a, b in lst[:pmax]:
            if v > 0: allowed[a:b] = True
    st = fs.run(sc, track, cues=allowed.astype(int))
    return fs.score(sc, track, st)

def job(a):
    k, pmax, price, off = a
    sc = prep(pub[k])
    r = run(sc, price, pmax=pmax, off=off)
    return a, r

if __name__ == "__main__":
    from multiprocessing import Pool
    W = [1, 1, 1.2, 1.2, 1.1]
    grid = [(pmax, price, off) for pmax in (None, 1, 2) for price in (1.5, 1.8, 2.1, 2.5, 4.0, 1e9) for off in (0.0, 0.003)]
    jobs = [(k, pm, pr, off) for (pm, pr, off) in grid for k in range(5)]
    with Pool(14) as pool: res = dict(pool.map(job, jobs, chunksize=1))
    for pm, pr, off in grid:
        line = "pmax %-4s price %-5g off %-5g" % (pm, pr, off); tot = 0
        for k in range(5):
            r = res[(k, pm, pr, off)]; tot += r["total"] * W[k]
            line += " | %s %.1f (dt%+.1f g%+.1f ev%d p%.1f e%.1f c%.1f f%.1f%s)" % (pub[k].name[:3], r["total"], r["dt"], r["soc"] - r["base_soc"], r["events"], r["pace"], r["energy"], r["chatter"], r["f1"], " FAIL" if r["fails"] else "")
        print(line, "| W %.2f" % (tot / 5.5), flush=True)
