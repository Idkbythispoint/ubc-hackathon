import sys, numpy as np
sys.path.insert(0, r"D:\GPTcode\hackathon\BC Hacks - CSCU Partnership\solution")
import hind_blocks2 as hb
for name in ("ds1_unmanaged","ds5_time_optimal"):
    off,row,df,tdf,f1v,laps,lap,dist=hb.load(name)
    dnb=np.array([off.lookup_track_context(tdf,float(x))["dist_to_next_brake_m"] for x in dist])
    thr=df.throttle_pct.values; brk=df.brake_pct.values
    win=(dnb>=10)&(dnb<=85)&(brk==0)
    acts=(thr>5)&(brk<=1)
    print(name, "rows",len(df),"laps",laps)
    print(" window rows",win.sum()," window&acts",(win&acts).sum()," window&free(thr<=5, brk==0)",(win&~acts).sum(), " far rows",(dnb>90).sum())
    print(" brake rows",(brk>0).sum(), " dnb<10 rows",(dnb<10).sum(), "brk>0 & dnb in 10..85", ((brk>0)&(dnb>=10)&(dnb<=85)).sum())
    # track structure
    t=tdf
    print(t.columns.tolist()); 
    L=np.flatnonzero(lap==5); 
    for i in L[::8]:
        print("  d %6.1f dnb %5.1f thr %5.1f brk %5.1f win %d"%(dist[i],dnb[i],thr[i],brk[i],win[i]))
    break
