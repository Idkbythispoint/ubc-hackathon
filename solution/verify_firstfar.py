"""verify_firstfar.py - a switch exactly on the first row beyond 90 m after three counted switches in the approach:
scorer must book 1 event for that approach (3 - 2), not 2."""
import numpy as np
import hind_blocks2 as hb
from hind_blocks3 import viterbi_exact
import verify_common as vc

NAME = "ds1_unmanaged"
dnb, far = vc.dnb_far(NAME)
n = len(dnb)
ff = np.flatnonzero(far & ~np.r_[False, far[:-1]])
cue = np.zeros(n, np.int8)
used = 0
for a in ff[2:12]:                      # 10 approaches, each ending at first far row a
    # three near switches before a: on at a-30, off at a-20, on at a-10 (stays on), then off exactly at first far row a
    cue[a - 30:a - 20] = 1; cue[a - 10:a] = 1; used += 1
ev_own, unb = vc.events_scorer_rule(cue, dnb)
ev_dp = vc.events_dp_assumed(cue, far)
r = hb.score(NAME, cue)
print("approaches", used, "scorer events", r["events"], "own", ev_own, "dp", ev_dp, "(1 per approach expected = %d; 2 per approach would be %d)" % (used, 2 * used))
# the DP must also price it the same way: tiny instance check
v = np.r_[[1.0] * 3, [-0.01] * 2, [1.0] * 3, [-5.0] * 2]; f = np.r_[[False] * 8, [True] * 2]
print("dp cost model on [on,off,on, off at first far]:", vc.events_dp_assumed(np.r_[1, 1, 1, 0, 0, 1, 1, 1, 0, 0], f))
