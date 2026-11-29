"""st_regress.py - re-run a few rows of an ha_eval result file with the current files and compare totals
(human-in-the-loop harness, NOT official).   st_regress.py <out.json> <strat> <n_rows>"""
import sys, json
import ha_eval as he
d = json.load(open(sys.argv[1])); name = sys.argv[2]; n = int(sys.argv[3])
he._S.update(d["strats"]) if hasattr(he, "_S") else None
rows = [r for r in d["rows"] if r["strat"] == name][:n]
for r in rows:
    kind = d["mode"]
    x = he.work((kind, r["stint"], name, r["level"], r["seed"]))
    print(r["stint"], r["level"], r["seed"], "file %.4f now %.4f" % (r["total_raw"], x["total_raw"]), "OK" if abs(r["total_raw"] - x["total_raw"]) < 1e-9 else "DIFF")
