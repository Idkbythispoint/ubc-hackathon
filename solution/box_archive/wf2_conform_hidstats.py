"""wf2_conform_hidstats.py: are the HID laps (organizers' hidden-family laps 1, 10, 21) like the public laps gen.py draws from?
Per lap: time, speed, throttle, brake, dc_power, current, energy counter, where the counter steps sit, what the scorer
would book (dE on rows with brake <= 1, row 0 excluded), implied resistance, and the nearest public lap by speed trace.
Prints each HID lap and the min / median / max of every metric over the laps of each gen.py style pool."""
import os, glob, numpy as np, pandas as pd
import fastsim as fs, gen

off = fs.official()


def metrics(d):
    ce = d.cum_energy_kwh.values.astype(float)
    dE = np.r_[0.0, np.diff(ce)]
    p = d.dc_power_kw.values.astype(float); I = d.bus_current_a.values.astype(float)
    V = d.bus_voltage_v.values.astype(float); soc = d.soc_pct.values.astype(float)
    brk = d.brake_pct.values > 1.0; thr = d.throttle_pct.values
    pdt = p * 0.1 / 3600.0
    ocv = np.array([fs.ocv(s) for s in soc])
    m = np.abs(I) > 20
    Rimp = np.median((ocv[m] - V[m]) / I[m]) if m.any() else np.nan
    Vimp = np.median(p[m] * 1000.0 / I[m]) if m.any() else np.nan   # P / I
    gross = np.maximum(0, dE).sum()
    book = np.maximum(0, dE[1:])[~brk[1:]].sum()
    return dict(rows=len(d), tlap=len(d) * 0.1, v_mean=d.speed_kmh.mean(), v_max=d.speed_kmh.max(), v_min=d.speed_kmh.min(),
                thr_mean=thr.mean(), thr_on=(thr > 5).mean(), brk_rows=int(brk.sum()), lift_rows=int((d.get("lift_and_coast_active", pd.Series(np.zeros(len(d)))) > 0).sum()),
                p_mean=p.mean(), p_max=p.max(), p_neg=int((p < 0).sum()), i_mean=I.mean(), i_max=I.max(),
                E_pdt=pdt.sum(), E_gross=gross, E_net=ce[-1] - ce[0], cnt_over_pdt=gross / max(1e-9, pdt.sum()),
                brake_share=np.maximum(0, dE)[brk].sum() / max(1e-9, gross), book=book, book_over_gross=book / max(1e-9, gross),
                corr_dE_p=np.corrcoef(dE[1:], p[1:])[0, 1], R_imp=Rimp, V_over_PI=Vimp, soc0=soc[0], soc1=soc[-1], ce0=ce[0],
                Vmin=V.min(), Imax_neg=I.min())


KEYS = ["rows", "tlap", "v_mean", "v_max", "v_min", "thr_mean", "thr_on", "brk_rows", "lift_rows", "p_mean", "p_max", "p_neg",
        "i_mean", "i_max", "E_pdt", "E_gross", "E_net", "cnt_over_pdt", "brake_share", "book", "book_over_gross", "corr_dE_p",
        "R_imp", "V_over_PI", "soc0", "soc1", "ce0", "Vmin"]

pub = {}
for n, f, ir, w in fs.PUBLIC:
    pub[n] = off.load_clean_csv(os.path.join(fs.DATA, f))
    print(n, "stint_phase values:", sorted(pub[n]["stint_phase"].astype(str).unique().tolist()) if "stint_phase" in pub[n] else None,
          "NaN cells:", int(pub[n].isna().sum().sum()), "first row:", pub[n].iloc[0][["speed_kmh", "throttle_pct", "dc_power_kw", "soc_pct", "cum_energy_kwh"]].to_dict())
hid = {}
for f in sorted(glob.glob(os.path.join(fs.ROOT, "Data for HID opperation", "*.csv"))):
    hid[os.path.basename(f)[:10]] = off.load_clean_csv(f)

rows = []
for n, df in pub.items():
    for L in range(1, 23):
        d = df[df.lap == L].reset_index(drop=True)
        r = metrics(d); r["src"] = n; r["lap"] = L; rows.append(r)
P = pd.DataFrame(rows)
H = []
for k, d in hid.items():
    r = metrics(d); r["src"] = k; r["lap"] = int(d.lap.iloc[0]); r["phase"] = str(d.stint_phase.iloc[0]); H.append(r)
Hd = pd.DataFrame(H)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
print("\nHID laps:")
print(Hd.set_index("src")[KEYS + ["phase"]].T.to_string(float_format=lambda x: "%.4f" % x))

# style pools as gen.py uses them
pools = {st: (fs.PUBLIC[ds][0], lo, hi) for st, (ds, lo, hi) in gen.STYLES.items()}
print("\nPublic lap pools (min / median / max over the laps gen.py draws from):")
for k in KEYS:
    line = "%-16s" % k
    for st, (n, lo, hi) in pools.items():
        s = P[(P.src == n) & (P.lap >= lo) & (P.lap <= hi)][k]
        line += " | %-7s %9.3f %9.3f %9.3f" % (st, s.min(), s.median(), s.max())
    line += " || HID " + " ".join("%9.4f" % v for v in Hd[k])
    print(line)

# nearest public lap by speed trace and by power trace (interpolated on lap distance)
grid = np.arange(5, 985, 1.0)
def tr(d, c):
    x = d.lap_distance_m.values; o = np.argsort(x)
    return np.interp(grid, x[o], d[c].values[o])
print("\nNearest public laps (RMS over lap distance 5-985 m):")
for k, d in hid.items():
    for c in ("speed_kmh", "dc_power_kw", "bus_current_a", "throttle_pct"):
        h = tr(d, c); best = []
        for n, df in pub.items():
            for L in range(1, 23):
                q = df[df.lap == L]
                best.append((float(np.sqrt(np.mean((tr(q, c) - h) ** 2))), n, L))
        best.sort()
        print("  %s %-14s best %s | median over all public laps %.3f" % (k, c, ", ".join("%s L%d %.3f" % (b[1], b[2], b[0]) for b in best[:4]),
                                                                       np.median([b[0] for b in best])))
# are the three HID laps the same lap with different electrics?
ks = list(hid)
for i in range(len(ks)):
    for j in range(i + 1, len(ks)):
        a, b = hid[ks[i]], hid[ks[j]]
        if len(a) == len(b):
            print("  %s vs %s: max|d speed| %.3f max|d throttle| %.3f max|d brake| %.3f max|d lapdist| %.3f max|d power| %.3f max|d current| %.3f" % (
                ks[i], ks[j], np.abs(a.speed_kmh.values - b.speed_kmh.values).max(), np.abs(a.throttle_pct.values - b.throttle_pct.values).max(),
                np.abs(a.brake_pct.values - b.brake_pct.values).max(), np.abs(a.lap_distance_m.values - b.lap_distance_m.values).max(),
                np.abs(a.dc_power_kw.values - b.dc_power_kw.values).max(), np.abs(a.bus_current_a.values - b.bus_current_a.values).max()))
P.to_csv("wf2_conform_publaps.csv", index=False); Hd.to_csv("wf2_conform_hidlaps.csv", index=False)
