"""st_trace.py - trace one generated / public stint under a human level around the lowest-voltage row
(human-in-the-loop harness, NOT the official score).

  st_trace.py <gen_seed|dsN> <file> '<cfg json>' <level> <seed> [pedal 0/1] [rows_before] [rows_after]
"""
import sys, os, json
import numpy as np
import human_sim as hs
import ha_eval as he

a = sys.argv[1:]
sid, f, cfg, level, seed = a[0], a[1], json.loads(a[2]), a[3], int(a[4])
pedal = int(a[5]) if len(a) > 5 else 0
nb = int(a[6]) if len(a) > 6 else 40
na = int(a[7]) if len(a) > 7 else 10
if sid.startswith("ds"):
    sc = [v for k, v in hs.public().items() if k.startswith(sid)][0]; gen = False
else:
    sc = hs.generated(int(sid)); gen = True
ocv = hs.fs.ocv if gen else hs.ocv_test
rng = np.random.default_rng([1 if gen else 0, int(sc.sid), seed])
m = he.make({"file": f, "cfg": cfg})
st = hs.run(sc, hs.track(), step_fn=m.step, human=hs.load_levels()[level], rng=rng, pedal=bool(pedal), ocv=ocv, record=True)
r = hs.score(st, hs.baseline(sc, hs.track(), ocv=ocv))
rec = st["rec"]; j = st["human"]["min_v_row"]
print("total %.2f fails %s minV %.1f row %d lap %d kind %s" % (r["total"], r["fails"], r["min_v"], j, sc.lap[j], getattr(sc, "kind", "")))
P = m._POLICY
print("don", P.don[-12:], "doff", P.doff[-12:], "lead", P.lead_rows(), "miss", P.h_miss)
tr = hs.track()
for i in range(max(0, j - nb), min(sc.n, j + na)):
    ti = int(round(sc.lapd[i])) if sc.lapd[i] == sc.lapd[i] else 0
    ti = max(0, min(tr.n - 1, ti))
    print("%5d lap %2d d %7.1f dnb %6.1f thr %5.1f brk %4.1f pwr %6.2f cur %6.1f | cue %d app %d coast %d %-7s | V %6.1f" % (
        i, sc.lap[i], sc.lapd[i], tr.dnb[ti], sc.thr[i], sc.brk[i], sc.pwr[i], sc.cur[i], rec["cue"][i], rec["app"][i], rec["coast"][i],
        rec["reasons"][i], rec["volt"][i]))
