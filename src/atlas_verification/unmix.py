"""Per-pixel unmixing of the translucent elevation shading on p15.
Observed = (1-a)*base + a*S. S estimated as the 99th-percentile 'lightest' shading colour."""
import numpy as np, pandas as pd
exec(open('pixel_verify.py').read().split("rows=[]")[0])
S=np.array([166.,177.,200.])
BASES={"Rural area":(136,136,136),"Forest":(108,136,96),"City":(216,204,176),"Industrial area":(84,80,72),
       "Capital":(200,160,36),"River":(72,132,208),"Reservoir":(28,76,152)}
names=list(BASES); Bv=np.array([BASES[k] for k in names],float)
O=L.astype(float)
res=[];alph=[]
for b in Bv:
    d=S-b; v=O-b; a=np.clip((v@d)/(d@d),0,1); fit=b+a[...,None]*d; res.append(np.linalg.norm(O-fit,axis=-1)); alph.append(a)
res=np.stack(res,-1); alph=np.stack(alph,-1)
bi=res.argmin(-1); br=res.min(-1); ba=np.take_along_axis(alph,bi[...,None],-1)[...,0]
airport=np.linalg.norm(O-np.array([182,188,202]),axis=-1)<10
np.save('unmix_base.npy',bi); np.save('unmix_alpha.npy',ba); np.save('unmix_res.npy',br)
rows=[]
for rj in range(1,17):
    for ci in range(32):
        x0,x1,y0,y1=box(ci,rj)
        X0,X1,Y0,Y1=max(int(np.ceil(x0+4)),0),min(int(x1-4),W),max(int(np.ceil(y0+4)),0),min(int(y1-4),H)
        r={'Region':f'{COLS[ci]}{rj}'}
        if X1<=X0 or Y1<=Y0: rows.append(r); continue
        m=terr[Y0:Y1,X0:X1]&~cont[Y0:Y1,X0:X1]&(br[Y0:Y1,X0:X1]<14)
        n=m.sum(); r['unmix_px']=int(n)
        if n==0: rows.append(r); continue
        b=bi[Y0:Y1,X0:X1][m]; a=ba[Y0:Y1,X0:X1][m]; ap=airport[Y0:Y1,X0:X1][m]
        r['U_opaque_shading']=round(float((a>0.8).mean()),3)
        r['U_shaded_any']=round(float((a>0.12).mean()),3)
        r['U_airport_flat']=round(float(ap.mean()),3)
        for k,nm in enumerate(names):
            sel=(b==k)&(a<=0.8)&~ap
            r['U_'+nm]=round(float(sel.mean()),3)
        r['U_mean_alpha']=round(float(a.mean()),3)
        rows.append(r)
pd.DataFrame(rows).to_csv('unmix_evidence.csv',index=False)
