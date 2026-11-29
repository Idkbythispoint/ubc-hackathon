"""st_an.py - analysis of ha_eval.py result files (human-in-the-loop harness, NOT the official score).

  st_an.py <out.json> [<out2.json> ...] [--base=name] [--fails]

Per strategy and level: mean, SE over stints (seeds averaged within a stint first, so SE uses n = stints),
gate fails (and which gates), lowest V overall and by stint kind; paired difference vs the base strategy with
the per-stint SE (n = stints) and the naive per-run SE.  --fails lists every failing run.
"""
import sys, json
from collections import defaultdict
import numpy as np

W = {"ds1_unmanaged": 1.0, "ds2_lift_coast": 1.0, "ds3_hard_push": 1.2, "ds4_noisy_ir": 1.2, "ds5_time_optimal": 1.1}


def load(paths):
    rows = []; mode = None
    for p in paths:
        d = json.load(open(p)); mode = d["mode"]; rows += d["rows"]
    return mode, rows


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = dict(a[2:].split("=", 1) if "=" in a else (a[2:], "1") for a in sys.argv[1:] if a.startswith("--"))
    mode, rows = load(args)
    names = []; levels = []
    for r in rows:
        if r["strat"] not in names: names.append(r["strat"])
        if r["level"] not in levels: levels.append(r["level"])
    base = flags.get("base", names[0])
    by = defaultdict(list)
    for r in rows:
        by[(r["strat"], r["level"], r["stint"])].append(r)
    for lv in levels:
        print("== level %s" % lv)
        stints = sorted({r["stint"] for r in rows if r["level"] == lv}, key=str)
        for s in names:
            rr = [x for t in stints for x in by.get((s, lv, t), [])]
            if not rr:
                continue
            per = {t: np.mean([x["total"] for x in by[(s, lv, t)]]) for t in stints if by.get((s, lv, t))}
            fails = [x for x in rr if x["fails"]]
            fk = defaultdict(int)
            for x in fails:
                for f in (x["fails"] if isinstance(x["fails"], list) else [x["fails"]]):
                    fk[str(f).split(" ")[0][:12]] += 1
            kinds = defaultdict(list)
            for x in rr:
                kinds[x.get("kind", "?")].append(x["min_v"])
            kv = " ".join("%s %.1f" % (k, min(v)) for k, v in sorted(kinds.items()))
            if mode == "pub":
                tot = sum(W[t] * per[t] for t in per) / sum(W[t] for t in per)
                head = "weighted %6.2f  %s" % (tot, " ".join("%5.2f" % per[t] for t in W if t in per))
            else:
                v = np.array(list(per.values()))
                head = "mean %6.3f se %.3f (n %d stints, %d runs)" % (v.mean(), v.std(ddof=1) / len(v) ** 0.5 if len(v) > 1 else 0, len(v), len(rr))
            print("  %-12s %s | fails %d %s | minV %.1f [%s]" % (s, head, len(fails), dict(fk), min(x["min_v"] for x in rr), kv))
        for s in names:
            if s == base:
                continue
            dd = []; dr = []
            for t in stints:
                b = {x["seed"]: x["total"] for x in by.get((base, lv, t), [])}
                v = [x["total"] - b[x["seed"]] for x in by.get((s, lv, t), []) if x["seed"] in b]
                if v:
                    dd.append(np.mean(v)); dr += v
            if dd:
                dd = np.array(dd); dr = np.array(dr)
                se = dd.std(ddof=1) / len(dd) ** 0.5 if len(dd) > 1 else 0.0
                if mode == "pub":
                    print("  paired %-12s - %s: %+6.3f (per-stint mean, n %d; per-run se %.3f n %d)" % (s, base, dd.mean(), len(dd), dr.std() / len(dr) ** 0.5, len(dr)))
                else:
                    print("  paired %-12s - %s: %+6.3f +- %.3f (n %d stints) [%.1f SE]" % (s, base, dd.mean(), se, len(dd), dd.mean() / se if se > 0 else 0))
    if "fails" in flags:
        for r in rows:
            if r["fails"]:
                h = r.get("human", {})
                print("FAIL", r["strat"], r["level"], r["stint"], r.get("kind"), "seed", r["seed"], r["fails"], "minV %.1f" % r["min_v"],
                      {k: h.get(k) for k in ("prot_blocks", "prot_blocks_missed", "prot_rows_unapplied", "min_v_lap", "min_v_cue", "min_v_app", "min_v_reason") if k in h})


if __name__ == "__main__":
    main()
