"""st_kind.py - paired differences vs a base strategy split by stint kind (human-in-the-loop harness, NOT official).
  st_kind.py <out.json> <base> [level]"""
import sys, json
from collections import defaultdict
import numpy as np
d = json.load(open(sys.argv[1])); base = sys.argv[2]; lv = sys.argv[3] if len(sys.argv) > 3 else "typical"
by = defaultdict(dict); kind = {}
for r in d["rows"]:
    if r["level"] != lv: continue
    by[r["strat"]].setdefault(r["stint"], []).append((r["seed"], r["total"])); kind[r["stint"]] = r["kind"]
for s in by:
    if s == base: continue
    out = []
    for k in sorted(set(kind.values())):
        dd = []
        for t, v in by[s].items():
            if kind[t] != k or t not in by[base]: continue
            b = dict(by[base][t]); x = [tot - b[sd] for sd, tot in v if sd in b]
            if x: dd.append(np.mean(x))
        if len(dd) > 1:
            dd = np.array(dd); out.append("%s %+.2f+-%.2f (n%d)" % (k, dd.mean(), dd.std(ddof=1) / len(dd) ** .5, len(dd)))
    print("%-14s %s" % (s, " | ".join(out)))
