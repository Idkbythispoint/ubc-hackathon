import sys, numpy as np
sys.path.insert(0, r"D:\GPTcode\hackathon\BC Hacks - CSCU Partnership\solution")
import hind_blocks2 as hb
name=sys.argv[1]; cue=np.load(sys.argv[2]); L=int(sys.argv[3])
off,row,df,tdf,f1v,laps,lap,dist=hb.load(name)
dnb=np.array([off.lookup_track_context(tdf,float(x))["dist_to_next_brake_m"] for x in dist])
thr=df.throttle_pct.values; brk=df.brake_pct.values; sp=df.speed_kmh.values
win=(dnb>=10)&(dnb<=85)&(brk==0)
k=np.flatnonzero(lap==L)
seg=[]; 
for i in k:
    st=("B" if brk[i]>0 else ("t" if thr[i]>5 else "c"))
    seg.append(st)
# print compressed per row strings: line per 50 rows
for s in range(0,len(k),60):
    ii=k[s:s+60]
    print("%6.1f "%dist[ii[0]] + "".join(("B" if brk[i]>0 else ("T" if thr[i]>5 else ".")) for i in ii))
    print("   cue "+"".join("#" if cue[i] else " " for i in ii))
    print("   win "+"".join("w" if win[i] else ("f" if dnb[i]>90 else ("n" if dnb[i]<10 else " ")) for i in ii))
