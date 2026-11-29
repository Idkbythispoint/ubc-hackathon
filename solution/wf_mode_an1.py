import json, numpy as np
R = json.load(open("wf_mode_entry_350000_120.json"))
K = [1, 3, 5, 7, 9, 11, 13, 15, 17]
R.sort(key=lambda r: r["d"]["base"])
for r in R:
    b = r["d"]["base"]; P = r["p"]["tot"]
    V = [r["sw"][str(k)]["tot"] - P for k in K]
    pj = {x["L"]: x["proj"] for x in r["plaps"]}
    print("%d %-4s %5.1f e%-4s def-p %+5.1f | V " % (r["seed"], r["kind"][:4], b, r["entry"], r["d"]["tot"] - P) +
          " ".join("%+5.1f" % v for v in V) + " | pj " + " ".join("%4.0f" % (pj.get(L) if pj.get(L) is not None else -99) for L in range(2, 22, 2)) +
          " " + "".join(s[0] for s in r["plan"]))
