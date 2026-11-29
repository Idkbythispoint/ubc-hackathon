"""st_vtrace.py - log human_aware's derate prediction per row on one stint (human-in-the-loop harness, NOT official).
  st_vtrace.py <gen_seed> <file> '<cfg>' <level> <seed> <row_lo> <row_hi>"""
import sys, json
import numpy as np
import human_sim as hs
import ha_eval as he
a = sys.argv[1:]
sc = hs.generated(int(a[0])); cfg = json.loads(a[2]); level = a[3]; seed = int(a[4]); lo, hi = int(a[5]), int(a[6])
m = he.make({"file": a[1], "cfg": cfg})
log = {}
orig = m._POLICY.__class__._vpred
def vp(self, tel, P):
    v = orig(self, tel, P)
    soc = float(tel.get("soc_pct", 50.0)); voc = self.m.ocv(soc); r = max(P.r_est, P.r_now) * self.m.CONFIG["r_factor"]
    disc = voc * voc - 4.0 * r * 75000.0
    v75 = voc - (voc - disc ** 0.5) / 2.0 if disc > 0 else 0.0
    log[self.tick - 1] = (v, v75, voc, r)
    return v
m._POLICY.__class__._vpred = vp
rng = np.random.default_rng([1, int(sc.sid), seed])
st = hs.run(sc, hs.track(), step_fn=m.step, human=hs.load_levels()[level], rng=rng, ocv=hs.fs.ocv, record=True)
rec = st["rec"]
for i in range(lo, hi):
    l = log.get(i)
    print("%5d thr %5.1f pwr %6.2f cue %d app %d V %6.1f  vp %s" % (i, sc.thr[i], sc.pwr[i], rec["cue"][i], rec["app"][i], rec["volt"][i],
          "%6.1f v75 %6.1f voc %6.1f r %.4f" % l if l else "-"))
