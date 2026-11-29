"""human_report.py <pub.json> [gen.json] - markdown tables from human_eval.py output (prints to stdout)."""
import sys, json
import numpy as np

W = {"ds1_unmanaged": 1.0, "ds2_lift_coast": 1.0, "ds3_hard_push": 1.2, "ds4_noisy_ir": 1.2, "ds5_time_optimal": 1.1}
ST = list(W)
SN = {"sub": "submission", "v2": "driver_mode_v2 (snapshot)", "dme": "dm_edges (ds1/ds5 only)", "v2live": "driver_mode_v2 (live)"}


def m(x):
    return float(np.mean(x)) if len(x) else float("nan")


def pub_tables(rows):
    strats = [s for s in ("sub", "v2", "dme", "v2live") if any(r["strat"] == s for r in rows)]
    levels = []
    for r in rows:
        if r["level"] not in levels:
            levels.append(r["level"])
    order = ["perfect", "good", "typical", "tired"] + sorted(l for l in levels if l.startswith("delay")) + sorted(l for l in levels if l.startswith("miss"))
    levels = [l for l in order if l in levels] + [l for l in levels if l not in order]
    by = {}
    for r in rows:
        by.setdefault((r["strat"], r["level"], r["stint"]), []).append(r)
    print("### Public stints: mean total per stint (10 human seeds; perfect = 1 deterministic run)\n")
    for s in strats:
        sts = [t for t in ST if (s, "perfect", t) in by or any((s, l, t) in by for l in levels)]
        print("**%s**\n" % SN[s])
        print("| level | " + " | ".join(t[:3] for t in sts) + " | weighted | vs perfect | gate fails (runs) | lowest V | mean dt (s) | mean saved (%) | blocks followed / shown |")
        print("|---" * (len(sts) + 7) + "|")
        base = None
        for lv in levels:
            cells = []; wsum = 0.0; ws = 0.0; nf = 0; mv = 1e9; dts = []; svs = []; fo = 0; sh = 0
            for t in sts:
                rr = by.get((s, lv, t), [])
                if not rr:
                    cells.append("-"); continue
                cells.append("%.2f" % m([r["total"] for r in rr]))
                wsum += W[t] * m([r["total"] for r in rr]); ws += W[t]
                nf += sum(1 for r in rr if r["fails"]); mv = min(mv, min(r["min_v"] for r in rr))
                dts += [r["dt"] for r in rr]; svs += [r["saved"] for r in rr]
                fo += sum(r["human"]["followed"] for r in rr); sh += sum(r["human"]["blocks"] for r in rr)
            if not ws:
                continue
            wm = wsum / ws
            if lv == "perfect":
                base = wm
            print("| %s | %s | %.2f | %s | %d | %.2f | %.2f | %.2f | %.1f %% |" % (
                lv, " | ".join(cells), wm, "%+.2f" % (wm - base) if base is not None else "-", nf, mv, m(dts), m(svs), 100.0 * fo / max(1, sh)))
        print()
    print("### Public stints, detail for the four error levels (mean over seeds; lowest V = min over seeds)\n")
    print("| strategy | stint | level | total (sd) | pace | energy | chatter | F1 pts | events | dt (s) | saved (%) | lowest V | fails | blocks shown | missed | followed | effective | displayed rows applied | protective blocks (missed) | protective rows not applied |")
    print("|---" * 20 + "|")
    for s in strats:
        for t in ST:
            for lv in ("perfect", "good", "typical", "tired"):
                rr = by.get((s, lv, t), [])
                if not rr:
                    continue
                H = [r["human"] for r in rr]
                print("| %s | %s | %s | %.2f (%.2f) | %.2f | %.2f | %.2f | %.2f | %.0f | %.2f | %.2f | %.2f | %d | %.0f | %.1f | %.1f | %.1f | %.1f %% | %.1f (%.1f) | %.1f |" % (
                    s, t[:3], lv, m([r["total"] for r in rr]), float(np.std([r["total"] for r in rr])), m([r["pace"] for r in rr]),
                    m([r["energy"] for r in rr]), m([r["chatter"] for r in rr]), m([r["f1pts"] for r in rr]), m([r["events"] for r in rr]),
                    m([r["dt"] for r in rr]), m([r["saved"] for r in rr]), min(r["min_v"] for r in rr), sum(1 for r in rr if r["fails"]),
                    m([h["blocks"] for h in H]), m([h["missed"] for h in H]), m([h["followed"] for h in H]), m([h["effective"] for h in H]),
                    100.0 * m([h["disp_elig_applied"] / max(1, h["disp_elig"]) for h in H]),
                    m([h["prot_blocks"] for h in H]), m([h["prot_blocks_missed"] for h in H]), m([h["prot_rows_unapplied"] for h in H])))
    print()


def gen_tables(rows):
    strats = [s for s in ("sub", "v2", "v2live") if any(r["strat"] == s for r in rows)]
    levels = []
    for r in rows:
        if r["level"] not in levels:
            levels.append(r["level"])
    print("### Generated stints (seeds 5400000+, kind mix): per-stint mean over human seeds, then mean over stints\n")
    print("| strategy | level | stints | runs | mean total | low-charge mean (n) | base>=0 mean | gate-fail runs (soc/volt/power) | stints failing in any seed | lowest V | runs minV<393 | runs SoC<3 | mean dt | mean saved | blocks followed / shown |")
    print("|---" * 15 + "|")
    per = {}
    for s in strats:
        for lv in levels:
            rr = [r for r in rows if r["strat"] == s and r["level"] == lv]
            if not rr:
                continue
            st = {}
            for r in rr:
                st.setdefault(r["stint"], []).append(r)
            pm = {k: m([x["total"] for x in v]) for k, v in st.items()}
            per[(s, lv)] = pm
            low = [k for k, v in st.items() if v[0]["base_soc"] < 0]
            hi = [k for k in st if k not in low]
            fl = {"soc": 0, "volt": 0, "power": 0}
            for r in rr:
                for g in r["fails"]:
                    fl[g] += 1
            print("| %s | %s | %d | %d | %.3f | %.3f (%d) | %.3f | %d (%d/%d/%d) | %d | %.2f | %d | %d | %.2f | %.2f | %.1f %% |" % (
                s, lv, len(st), len(rr), m(list(pm.values())), m([pm[k] for k in low]), len(low), m([pm[k] for k in hi]),
                sum(1 for r in rr if r["fails"]), fl["soc"], fl["volt"], fl["power"], sum(1 for v in st.values() if any(x["fails"] for x in v)),
                min(r["min_v"] for r in rr), sum(1 for r in rr if r["min_v"] < 393.0), sum(1 for r in rr if r["soc"] < 3.0),
                m([r["dt"] for r in rr]), m([r["saved"] for r in rr]),
                100.0 * sum(r["human"]["followed"] for r in rr) / max(1, sum(r["human"]["blocks"] for r in rr))))
    print()
    for s in strats:
        if (s, "perfect") not in per:
            continue
        for lv in levels:
            if lv == "perfect" or (s, lv) not in per:
                continue
            a, b = per[(s, "perfect")], per[(s, lv)]
            ks = [k for k in a if k in b]
            d = np.array([b[k] - a[k] for k in ks])
            low = [k for k in ks if [r for r in rows if r["stint"] == k][0]["base_soc"] < 0]
            dl = np.array([b[k] - a[k] for k in low])
            print("- %s, %s minus perfect (paired per stint): %+.3f +- %.3f (n %d; worst %+.2f) | low-charge %+.3f (n %d)" % (
                SN[s], lv, d.mean(), d.std(ddof=1) / len(d) ** 0.5, len(d), d.min(), dl.mean() if len(dl) else float("nan"), len(dl)))
            pv = {r["stint"]: r["min_v"] for r in rows if r["strat"] == s and r["level"] == "perfect"}
            hv = {}
            for r in rows:
                if r["strat"] == s and r["level"] == lv:
                    hv[r["stint"]] = min(hv.get(r["stint"], 1e9), r["min_v"])
            dv = np.array([hv[k] - pv[k] for k in ks])
            k_lo = min(ks, key=lambda k: hv[k])
            H = [r["human"] for r in rows if r["strat"] == s and r["level"] == lv]
            print("  - lowest bus voltage: worst seed per stint minus perfect: mean %+.2f V, worst %+.2f V; lowest %.2f V on stint %s "
                  "(perfect %.2f V) | protective blocks shown per run %.2f, missed %.2f, protective coast rows not applied per run %.2f" % (
                      dv.mean(), dv.min(), hv[k_lo], k_lo, pv[k_lo], m([h["prot_blocks"] for h in H]), m([h["prot_blocks_missed"] for h in H]),
                      m([h["prot_rows_unapplied"] for h in H])))
    print()


if __name__ == "__main__":
    pub_tables(json.load(open(sys.argv[1]))["rows"])
    if len(sys.argv) > 2:
        gen_tables(sum((json.load(open(f))["rows"] for f in sys.argv[2].split(",")), []))
