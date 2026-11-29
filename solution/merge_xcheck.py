"""merge_xcheck.py <out.json> [name] - every driver-rule violation the independent checker finds must be one the policy
flagged as a protective break; also the shortest block cut by the end of the stint."""
import sys, json
d = json.load(open(sys.argv[1])); nm = sys.argv[2] if len(sys.argv) > 2 else "final"
rr = [r for r in d["rows"] if r["name"] == nm]
bad = []; nsg = npol_sg = nlap = npol_mb = 0; ends = []
for r in rr:
    q = r["rules"]; v = r["viol"]
    nsg += q["n_short_gap"]; npol_sg += v["short_gap"]; nlap += q["laps_over12"]; npol_mb += v["maxb"]
    if q["n_short_block"] > 0 or q["n_short_gap"] > v["short_gap"] or (q["laps_over12"] > 0 and v["maxb"] == 0):
        bad.append((r["seed"], q["n_short_block"], q["n_short_gap"], v))
    if q["end_block"]:
        ends.append((r["seed"], round(q["end_block_s"], 3)))
print("%s: %d stints | checker short gaps %d (policy-flagged protective short gaps %d) | checker laps>12 %d (policy protective over-cap blocks %d)"
      % (nm, len(rr), nsg, npol_sg, nlap, npol_mb))
print("violations not explained by a flagged protective cue:", bad)
print("stints with protective breaks: %d; blocks cut by the stint end: %d, shortest %s" % (
    sum(1 for r in rr if sum(r["viol"].values()) > 0), len(ends), min(ends, key=lambda x: x[1]) if ends else None))
print("max blocks in a lap without protection involved:", max(r["rules"]["max_bpl"] for r in rr if r["viol"]["maxb"] == 0))
clean = [r for r in rr if sum(r["viol"].values()) == 0]
print("stints with no protective flag: %d | their short blocks %d, short gaps %d, laps>12 %d, max blocks/lap %d" % (
    len(clean), sum(r["rules"]["n_short_block"] for r in clean), sum(r["rules"]["n_short_gap"] for r in clean),
    sum(r["rules"]["laps_over12"] for r in clean), max(r["rules"]["max_bpl"] for r in clean)))
print("end-cut blocks under 0.5 s:", [(r["seed"], round(r["rules"]["end_block_s"], 3)) for r in rr if r["rules"]["end_block"] and r["rules"]["end_block_s"] < 0.5])
