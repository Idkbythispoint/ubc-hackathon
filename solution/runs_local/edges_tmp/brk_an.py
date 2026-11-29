import sys, numpy as np
sys.path.insert(0, r"D:\GPTcode\hackathon\BC Hacks - CSCU Partnership\solution")
import hind_blocks2 as hb
name=sys.argv[1]; cue=np.load(sys.argv[2])
off,row,df,tdf,f1v,laps,lap,dist=hb.load(name)
brk=df.brake_pct.values>0; thr=df.throttle_pct.values
e=np.diff(np.concatenate([[0],cue,[0]])); on=np.flatnonzero(e==1); of=np.flatnonzero(e==-1)
head=tail=inner=whole=0; nb_with_inner=0; tailfree=0
for a,b in zip(on,of):
    bb=brk[a:b]
    if bb.all(): whole+=len(bb); continue
    nz=np.flatnonzero(~bb); h=nz[0]; t=len(bb)-1-nz[-1]
    head+=h; tail+=t; inn=bb[nz[0]:nz[-1]+1].sum(); inner+=inn; nb_with_inner+= inn>0
print(name,"blocks",len(on),"brake rows cued: head",head,"tail",tail,"inner",inner,"whole-block",whole,"blocks with inner brake",nb_with_inner)
# what comes after the brake rows inside blocks: acting rows count
