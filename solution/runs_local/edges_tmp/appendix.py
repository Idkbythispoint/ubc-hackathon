import json, collections
R=[json.loads(l) for l in open(r"D:\GPTcode\hackathon\BC Hacks - CSCU Partnership\solution\runs_local\dm_edges_runs.jsonl")]
print("runs", len(R), "gate failures", sum(r["gate"]!="PASS" for r in R))
G=collections.OrderedDict()
for r in R:
    v = r["cfg"].get("_v") or "direct p%.2f" % r["cfg"]["p"]
    G.setdefault((r["tag"], v, r["name"][:3]), []).append(r)
print("| tag | variant | stint | best p | total | pace | energy | ergo | events | F1 | blocks/lap (max) | med block | med gap | <0.5 blocks | <0.5 gaps | dt | mean of best 3 adjacent p |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for (tag,v,n),rr in G.items():
    rr=sorted(rr,key=lambda r:r["cfg"]["p"]); b=max(rr,key=lambda r:r["total"]); t=[r["total"] for r in rr]
    m3=max(sum(t[i:i+3])/3 for i in range(len(t)-2)) if len(t)>=3 else float("nan")
    print("| %s | %s | %s | %.2f | %.2f | %.2f | %.2f | %.2f | %d | %.3f | %.1f (%d) | %.2f | %.2f | %d | %d | %.2f | %s |"%(tag,v,n,b["cfg"]["p"],b["total"],*b["parts"],b["events"],b["f1"],b["blocks"],b["max_bpl"],b["med_on"],b["med_gap"],b["short_on"],b["short_gap"],b["dt"],"%.2f"%m3 if m3==m3 else "-"))
