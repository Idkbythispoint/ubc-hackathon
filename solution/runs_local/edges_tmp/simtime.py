"""Shortest block / gap of a dumped cue in the scorer's own clock (simulate_trace time_s, rows of 0.1/speed_ratio s)."""
import sys, numpy as np
sys.path.insert(0, r"D:\GPTcode\hackathon\BC Hacks - CSCU Partnership\solution")
import hind_blocks2 as hb
name, f = sys.argv[1], sys.argv[2]
off,row,df,tdf,f1v,laps,lap,dist=hb.load(name); cue=np.load(f); i=[0]
def step(tel,trk):
    o={"lift_cue":int(cue[i[0]])}; i[0]+=1; return o
tr,_=off.simulate_trace(df,tdf,step,ir_scale=row[2])
t=np.concatenate([[0.0],tr["time_s"].values])     # t[k] = end of row k-1
e=np.diff(np.concatenate([[0],cue,[0]])); on=np.flatnonzero(e==1); of=np.flatnonzero(e==-1)
bl=t[of]-t[on]; gp=t[on[1:]]-t[of[:-1]]
print(name, f.split("/")[-1], "sim-clock: shortest block %.3f s, shortest gap %.3f s, blocks < 0.5 s %d, gaps < 0.5 s %d, median block %.2f s, median gap %.2f s" % (bl.min(), gp.min(), (bl<0.5).sum(), (gp<0.5).sum(), np.median(bl), np.median(gp)))
