"""wf_pulse_prevlap.py <ds prefix|seed> [lams]: feasibility of planning ONE exact interval per stretch from a previous lap.
For each stretch, candidates (every interval, exact scorer dynamics, as hind_pulse.py) are built; then
  hind : best interval of the same stretch (full hindsight)
  prev : best interval of the matching stretch one lap earlier, mapped by lap distance
  memo : best interval of the matching stretch among the last 8 laps whose brake rows in the stretch agree best (not online)
are scored exactly with the fast simulator."""
import sys, numpy as np
import fastsim as fs, gen, harness as h
from fastsim import DT_S, VEH_MASS_KG, RHO_AIR, CDA, CRR, G
track = fs.load_track(); dnb_t = np.array(track.dnb); grade_t = np.array(track.grade)
def get_sc(a):
    if a.startswith("ds"):
        return [s for s in fs.load_public() if s.name.startswith(a)][0]
    s = int(a); return gen.random_scenario(np.random.default_rng(s), track, idx=s)
def tl(v, r):
    q = v / (r if r > 1.0 else 1.0)
    return DT_S / (0.75 if q < 0.75 else 1.10 if q > 1.10 else q)
def build(sc, GR=1):
    n = sc.n
    lapd = np.nan_to_num(np.array(sc.lapd)); ti = np.clip(np.round(lapd).astype(int), 0, track.n - 1)
    d = dnb_t[ti]; grade = grade_t[ti]; brk = np.array(sc.brk); thr = np.array(sc.thr); ref = np.array(sc.speed) / 3.6
    lap = np.array(sc.lap)
    win = (d >= 10) & (d <= 85) & (brk == 0)
    f_roll = CRR * VEH_MASS_KG * G
    vb = np.zeros(n); v = ref[0]
    for i in range(n):
        v = ref[i] if brk[i] > 1.0 else 0.75 * v + 0.25 * ref[i]
        vb[i] = v
    tb = np.array([tl(vb[i], ref[i]) for i in range(n)])
    def tail(v, j):
        ex = 0.0
        for k in range(j, min(n, j + 60)):
            if brk[k] > 1.0: break
            v = 0.75 * v + 0.25 * ref[k]
            ex += tl(v, ref[k]) - tb[k]
            if abs(v - vb[k]) < 0.01: break
        return ex
    instr = d <= 90
    edges = np.flatnonzero(np.diff(np.r_[0, instr.astype(int), 0]))
    S = list(zip(edges[::2], edges[1::2]))
    cwin = np.r_[0, np.cumsum(win)]; cnw = np.r_[0, np.cumsum(~win)]
    cands = []
    for a0, b0 in S:
        out = []
        for a in range(a0, b0, GR):
            v = vb[a - 1] if a > 0 else ref[0]; ex = 0.0
            for j in range(a, b0):
                if brk[j] > 1.0: v = ref[j]
                elif thr[j] > 5.0:
                    v = max(1.0, v - (0.5 * RHO_AIR * CDA * v * v + f_roll + VEH_MASS_KG * G * grade[j] / 100.0) / VEH_MASS_KG * DT_S)
                else: v = 0.75 * v + 0.25 * ref[j]
                ex += tl(v, ref[j]) - tb[j]
                out.append((a, j + 1, cwin[j + 1] - cwin[a], cnw[j + 1] - cnw[a], ex + tail(v, j + 1)))
        cands.append(np.array(out))
    return dict(n=n, lapd=lapd, lap=lap, brk=brk, S=S, cands=cands)
def choose(c, lam, CT=9e-4, kappa=0.3):
    val = CT * (c[:, 2] - kappa * c[:, 3]) - lam * c[:, 4]
    k = int(np.argmax(val))
    return (int(c[k, 0]), int(c[k, 1])) if val[k] > 0 else None
def run_mode(sc, B, lam, mode, base):
    n = B["n"]; lapd = B["lapd"]; lap = B["lap"]; brk = B["brk"]; S = B["S"]
    best = [choose(c, lam) for c in B["cands"]]
    keyd = [lapd[a0] for a0, b0 in S]
    cues = np.zeros(n, int)
    for si, (a0, b0) in enumerate(S):
        if mode == "hind":
            src = si
        else:
            prevs = [sj for sj in range(si) if abs(((keyd[sj] - keyd[si] + 600) % 1200) - 600) < 40 and lap[S[sj][0]] < lap[a0]][-8:]
            if not prevs: continue
            if mode == "prev":
                src = prevs[-1]
            else:
                def miss(sj):
                    pa = lapd[S[sj][0]:S[sj][1]][np.diff(np.r_[0, (brk[S[sj][0]:S[sj][1]] > 0).astype(int)]) == 1]
                    ca = lapd[a0:b0][np.diff(np.r_[0, (brk[a0:b0] > 0).astype(int)]) == 1]
                    return sum(1 for x in ca if not np.any(np.abs(pa - x) < 4)) + sum(1 for x in pa if not np.any(np.abs(ca - x) < 4))
                src = min(reversed(prevs), key=miss)
        bs = best[src]
        if bs is None: continue
        if mode == "hind":
            cues[bs[0]:bs[1]] = 1; continue
        la, lb = lapd[bs[0]], lapd[bs[1] - 1]
        seg = np.arange(a0, b0); L = lapd[seg]
        if la > lb:  # wraps the lap line
            L = np.where(L < 600, L + 1200, L); la2, lb2 = la, lb + 1200 if lb < la else lb
        else: la2, lb2 = la, lb
        on = seg[(L >= la2) & (L <= lb2)]
        if len(on): cues[on[0]:on[-1] + 1] = 1
    r = fs.score(sc, track, fs.run(sc, track, cues=list(cues)), base=base)
    return r
if __name__ == "__main__":
    sc = get_sc(sys.argv[1])
    lams = [float(x) for x in sys.argv[2].split(",")] if len(sys.argv) > 2 else [0.12, 0.14, 0.16, 0.18, 0.2]
    B = build(sc); base = fs.baseline(sc, track)
    m = h.fresh(); r0 = fs.score(sc, track, fs.run(sc, track, step_fn=m.step), base=base)
    print("%s base %.1f policy total %.2f f1 %.2f dt %+.2f" % (sc.name, r0["base_soc"], r0["total"], r0["f1"], r0["dt"]))
    for lam in lams:
        print("lam %.3f " % lam + " | ".join("%s %.2f f1 %.2f dt %+.2f" % (md, r["total"], r["f1"], r["dt"]) for md in ("hind", "prev", "memo") for r in [run_mode(sc, B, lam, md, base)]), flush=True)
