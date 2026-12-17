import numpy as np, pandas as pd
exec(open('pixel_verify.py').read().split("rows=[]")[0])
contd=ndi.binary_dilation(cont,iterations=2)
bi=np.load('unmix_base.npy'); ba=np.load('unmix_alpha.npy'); br=np.load('unmix_res.npy')
names=["Rural area","Forest","City","Industrial area","Capital","River","Reservoir"]
airport=np.linalg.norm(L-np.array([182,188,202]),axis=-1)<10
bridge=(np.linalg.norm(L-np.array([216,152,76]),axis=-1)<30)
VAL={"Capital":3300,"Industrial area":2300,"Bridge":2100,"City":1600,"Reservoir":1600,"Airport":1200,"Rural area":200,"Forest":100,"Mountain":50,"River":0}
rows=[]
for rj in range(1,17):
  for ci in range(32):
    x0,x1,y0,y1=box(ci,rj)
    X0,X1,Y0,Y1=max(int(np.ceil(x0+4)),0),min(int(x1-4),W),max(int(np.ceil(y0+4)),0),min(int(y1-4),H)
    reg=f'{COLS[ci]}{rj}'; r={'Region':reg}
    if X1<=X0 or Y1<=Y0: rows.append(r); continue
    s=(slice(Y0,Y1),slice(X0,X1))
    m=terr[s]&~contd[s]; n=int(m.sum()); r['n']=n
    bp=int(bridge[s].sum()); r['bridge_px']=bp
    if n==0: r['U_land']='' ; rows.append(r); continue
    ok=m&(br[s]<14); b=bi[s]; a=ba[s]; ap=airport[s]
    cats={}
    cats['Airport']=(m&ap).sum()/n
    cats['Mountain (opaque shading)']=(ok&(a>0.8)&~ap).sum()/n
    for k,nm in enumerate(names):
        sel=ok&(b==k)&(a<=0.8)&~ap
        if nm=='Rural area':
            cats['Rural area (unshaded)']=(sel&(a<0.25)).sum()/n
            cats['Light grey (shaded rural)']=(sel&(a>=0.25)).sum()/n
        else: cats[nm]=sel.sum()/n
    cats['unexplained']=1-sum(cats.values())
    for k,v in cats.items(): r['C_'+k]=round(float(v),3)
    # proposal
    thr={'Industrial area':0.2,'City':0.2,'Capital':0.2,'Reservoir':0.2,'River':0.2,'Airport':0.3}
    sig={k:v for k,v in cats.items() if v>=thr.get(k,0.05) and k!='unexplained'}
    map_={'Rural area (unshaded)':'Rural area','Light grey (shaded rural)':'Mountain','Mountain (opaque shading)':'Mountain'}
    cand={map_.get(k,k) for k in sig}
    if bp>=40: cand.add('Bridge')
    prop=max(cand,key=lambda k:VAL[k]) if cand else 'Undetermined'
    dom=max(sig,key=sig.get) if sig else ''
    r['U_dominant']=dom; r['U_land']=prop; r['U_candidates']='; '.join(sorted(cand,key=lambda k:-VAL[k]))
    r['U_mean_alpha']=round(float(a[ok].mean()),3) if ok.sum() else None
    rows.append(r)
U=pd.DataFrame(rows); U.to_csv('land_unmix_proposal.csv',index=False)
A=pd.read_csv('../../EWC26_Stage3_Atlas_512_v3_ORIGINAL.csv').set_index('Region')
J=U.set_index('Region').join(A[['FINAL Country inclusion','FINAL Land type','Land classification status','In 24-cell shading-sensitivity set']])
J=J[J['FINAL Country inclusion']!='Outside']
mm=J[J.U_land!=J['FINAL Land type']]
pd.set_option('display.width',260)
print(len(mm)); print(mm[['FINAL Land type','U_land','U_candidates','U_dominant','U_mean_alpha','n','C_unexplained','In 24-cell shading-sensitivity set']].to_string())
