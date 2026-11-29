"""wf2_vmode_an.py <pair json> <ref> <var> [<var> ...]: exact identity / concentration / kind split / false-entry count."""
import sys, json, numpy as np
R = json.load(open(sys.argv[1])); ref = sys.argv[2]
per = {}
for r in R: per.setdefault(r["name"], {})[r["seed"]] = r
b = per[ref]; S = sorted(b)
for v in sys.argv[3:]:
    p = per[v]
    mx = {k: max(abs((p[s][k] or 0) - (b[s][k] or 0)) for s in S) for k in ("tot", "minv", "soc", "dt")}
    ent = sum(1 for s in S if p[s]["entry"] != b[s]["entry"])
    d = np.array([p[s]["tot"] - b[s]["tot"] for s in S])
    se = d.std(ddof=1) / len(d) ** .5
    o = np.sort(d)[::-1]
    d3 = d.copy(); d3[np.argsort(d)[::-1][:3]] = 0.0
    print("%s vs %s: n %d mean %+.4f SE %.4f | max|d| tot %.3g minv %.3g soc %.3g dt %.3g, entry diffs %d | top3 %s | mean without top3 %+.4f (SE %.4f)" % (
        v, ref, len(S), d.mean(), se, mx["tot"], mx["minv"], mx["soc"], mx["dt"], ent, np.round(o[:3], 2).tolist(), d3.mean(), d3.std(ddof=1) / len(d3) ** .5))
    for kind in ("single", "composite", "endgame"):
        dk = np.array([p[s]["tot"] - b[s]["tot"] for s in S if b[s]["kind"] == kind])
        print("    %-9s n %4d mean %+.4f SE %.4f changed %d" % (kind, len(dk), dk.mean(), dk.std(ddof=1) / len(dk) ** .5, int((abs(dk) > 1e-9).sum())))
    fe = [(s, b[s]["base"], b[s]["entry"], p[s]["entry"], p[s]["tot"] - b[s]["tot"]) for s in S
          if p[s]["entry"] is not None and (b[s]["entry"] is None or p[s]["entry"] < b[s]["entry"]) and b[s]["base"] >= 25.0]
    print("    earlier/new entry on never-cue >= 25 %%: %d, negative %d, sum %+.2f %s" % (len(fe), sum(1 for x in fe if x[4] < 0), sum(x[4] for x in fe), [tuple(round(y, 2) if isinstance(y, float) else y for y in x) for x in fe][:10]))
