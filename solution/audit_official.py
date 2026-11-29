"""audit_official.py - re-score saved cue arrays with the official scorer (hind_blocks2.score -> test.py evaluate_scenario), single process."""
import sys, numpy as np
import hind_blocks2 as hb
NAMES = {"ds2": "ds2_lift_coast", "ds4": "ds4_noisy_ir"}
for f in sys.argv[1:]:
    pre = [k for k in NAMES if "_%s_" % k in f][0]
    r = hb.score(NAMES[pre], np.load(f).astype(int))
    print(f, "| official total %.2f parts %s events %d f1 %.3f blocks/lap %.1f" % (r["total"], r["parts"], r["events"], r["f1"], r["blocks"]))
