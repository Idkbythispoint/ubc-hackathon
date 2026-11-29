"""Numba version of the simulator for precomputed cue arrays (used for label search).
Same arithmetic as fastsim.run(cues=...)."""
import numpy as np
from numba import njit
import fastsim as fs

@njit(cache=True)
def _ocv(soc):
    s = soc / 100.0
    if s <= 0.0: return 392.0
    if s >= 1.0: return 588.0
    if s <= 0.05: return 392.0 + (448.0 - 392.0) * s / 0.05
    if s <= 0.15: return 448.0 + (476.0 - 448.0) * (s - 0.05) / 0.10
    if s <= 0.50: return 476.0 + (508.0 - 476.0) * (s - 0.15) / 0.35
    if s <= 0.85: return 508.0 + (556.0 - 508.0) * (s - 0.50) / 0.35
    return 556.0 + (588.0 - 556.0) * (s - 0.85) / 0.15

@njit(cache=True)
def sim(cues, speed, thr, brk, pwr, dE, rint, dnb, grade, soc0):
    n = len(cues)
    soc = soc0; cumE = 0.0; t = 0.0; v = speed[0] / 3.6
    min_v = 588.0; max_p = 0.0; chatter = 0; prev = 0; sw = 0
    tp = 0; fp = 0; fn = 0
    f_roll = 0.015 * 295.0 * 9.81
    for i in range(n):
        cue = 1 if cues[i] else 0
        db = dnb[i]
        if db <= 90.0:
            if cue != prev: sw += 1
        else:
            if sw > 2: chatter += sw - 2
            sw = 0
        prev = cue
        b = brk[i]
        win = (db >= 10.0) and (db <= 85.0) and (b == 0.0)
        if cue == 1:
            if win: tp += 1
            else: fp += 1
        elif win: fn += 1
        ref_v = speed[i] / 3.6
        ref_p = pwr[i] if pwr[i] > 0.0 else 0.0
        if b > 1.0:
            v = ref_v; p = 0.0; de = 0.0
        elif cue == 1 and thr[i] > 5.0:
            a_c = -(0.5 * 1.225 * 1.15 * v * v + f_roll + 295.0 * 9.81 * (grade[i] / 100.0)) / 295.0
            v = v + a_c * 0.10
            if v < 1.0: v = 1.0
            p = 0.15
            de = (p * 0.10) / 3600.0
        else:
            v = 0.75 * v + 0.25 * ref_v
            deficit = ref_v - v
            if deficit < 0.0: deficit = 0.0
            catch = (295.0 * v * deficit / 0.10) / 1000.0
            if catch > 12.0: catch = 12.0
            p = ref_p + 0.15 * catch
            if p > 75.0: p = 75.0
            de = dE[i] + (0.15 * catch * 0.10) / 3600.0
        rv = ref_v if ref_v > 1.0 else 1.0
        ratio = v / rv
        if ratio < 0.75: ratio = 0.75
        elif ratio > 1.10: ratio = 1.10
        t += 0.10 / ratio
        voc = _ocv(soc)
        r = rint[i]
        disc = voc * voc - 4.0 * r * (p * 1000.0)
        if disc < 0.0: disc = 0.0
        ib = (voc - np.sqrt(disc)) / (2.0 * r)
        vt = voc - ib * r
        cumE += de
        soc -= (de / 5.04) * 100.0
        if vt < min_v: min_v = vt
        if p > max_p: max_p = p
    return t, cumE, min_v, max_p, chatter, tp, fp, fn


class NB:
    """Array view of a fastsim.Scenario for the numba simulator."""
    def __init__(self, sc, track):
        self.sc = sc
        self.n = sc.n
        ti = np.clip(np.rint(np.nan_to_num(np.array(sc.lapd))).astype(np.int64), 0, track.n - 1)
        self.ti = ti
        self.dnb = np.array(track.dnb)[ti]
        self.grade = np.array(track.grade)[ti]
        self.speed = np.array(sc.speed); self.thr = np.array(sc.thr); self.brk = np.array(sc.brk)
        self.pwr = np.array(sc.pwr); self.dE = np.array(sc.dE); self.rint = np.array(sc.rint)
        self.lap = np.array(sc.lap); self.lapd = np.array(sc.lapd)
        self.scale = fs.TOTAL_LAPS / float(sc.logged_laps)
        self.base = self.stats(np.zeros(self.n, dtype=np.int64))

    def stats(self, cues):
        t, cumE, min_v, max_p, ch, tp, fp, fn = sim(np.asarray(cues, dtype=np.int64), self.speed, self.thr, self.brk,
                                                    self.pwr, self.dE, self.rint, self.dnb, self.grade, self.sc.soc0)
        prec = tp / max(1, tp + fp); rec = tp / max(1, tp + fn)
        return {"logged_laps": self.sc.logged_laps, "norm_time_s": t * self.scale,
                "norm_energy_kwh": cumE * self.scale,
                "norm_final_soc": 100.0 - cumE * self.scale / 5.04 * 100.0,
                "min_v": min_v, "max_p_kw": max_p, "chatter_events": ch,
                "spatial_f1": (2 * prec * rec) / max(1e-6, prec + rec), "tp": tp, "fp": fp, "fn": fn}

    def score(self, cues):
        return fs.score(self.sc, None, self.stats(cues), base=self.base)


if __name__ == "__main__":
    import time
    track = fs.load_track(); scs = fs.load_public()
    for sc in scs:
        nb = NB(sc, track)
        rng = np.random.default_rng(0); cues = (rng.random(sc.n) < 0.05).astype(np.int64)
        a = nb.stats(cues); b = fs.run(sc, track, cues=cues.tolist())
        diff = max(abs(a[k] - b[k]) for k in a)
        t0 = time.time()
        for _ in range(200): nb.stats(cues)
        print(sc.name, "max abs diff vs python sim:", diff, " %.3f ms/sim" % ((time.time() - t0) / 200 * 1000))
