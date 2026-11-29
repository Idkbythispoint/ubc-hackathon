import sys, numpy as np
sys.path.insert(0, r"D:\GPTcode\hackathon\BC Hacks - CSCU Partnership\solution")
import hind_blocks2 as hb
name, f = sys.argv[1], sys.argv[2]
off,row,df,tdf,f1v,laps,lap,dist=hb.load(name); cue=np.load(f)
t=df.time_s.values if "time_s" in df.columns else None
e=np.diff(np.concatenate([[0],cue,[0]])); on=np.flatnonzero(e==1); of=np.flatnonzero(e==-1)
ln=of-on; gp=on[1:]-of[:-1]
bpl=np.bincount(lap[on], minlength=laps+1)[1:]
print(name, f.split("\\")[-1], "blocks", len(on), "per lap max", bpl.max(), "mean %.2f"%bpl.mean(), "min block rows", ln.min(), "min gap rows", gp.min(),
      "| logged-time min block %.3f s, min gap %.3f s" % ((min(t[b-1]-t[a]+0.1 for a,b in zip(on,of))), min(t[a]-t[b-1]-0.1 for a,b in zip(on[1:],of[:-1]))) if t is not None else "")
