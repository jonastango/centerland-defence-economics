import numpy as np, pandas as pd, json
from PIL import Image
from scipy import ndimage as ndi
exec(open('pixel_verify.py').read().split("rows=[]")[0])  # reuse masks/defs
ev=pd.read_csv('pixel_evidence.csv').set_index('Region')
# country polygon from border stroke
border=(abs(L[...,0]-92)<30)&(L[...,1]<45)&(L[...,2]<45)&(AL>200)
poly=ndi.binary_fill_holes(ndi.binary_closing(border|terr,iterations=2))
bridge=(np.sqrt(((L-np.array([216,152,76]))**2).sum(-1))<30)&(np.sqrt(((T-np.array([216,152,76]))**2).sum(-1))<30)
np.save('poly.npy',poly)
out=[]
for reg in ev.index:
    i=0
    while reg[i].isalpha(): i+=1
    ci=COLS.index(reg[:i]); rj=int(reg[i:])
    x0,x1,y0,y1=box(ci,rj)
    X0,X1,Y0,Y1=max(int(round(x0)),0),min(int(round(x1)),W),max(int(round(y0)),0),min(int(round(y1)),H)
    e=ev.loc[reg]; r={'Region':reg}
    if X1<=X0 or Y1<=Y0: pf=0; tp=0; bp=0
    else:
        pf=poly[Y0:Y1,X0:X1].mean(); tp=int(terr[Y0:Y1,X0:X1].sum()); bp=int(bridge[Y0:Y1,X0:X1].sum())
    r['poly_frac']=round(float(pf),4); r['terr_px_full']=tp; r['bridge_px']=bp
    if pf==0 or tp<5: inc='Outside'
    elif pf>=0.995: inc='Inside'
    elif tp>=20: inc='Partial'
    else: inc='Ambiguous sliver'
    r['P_inclusion']=inc
    if inc in('Outside',): out.append(r); continue
    tv={k:e.get('T_'+k,0) for k in ["Very Low","Low","Medium","High","Very High"]}
    riv=e.get('T_River',0); s=sum(tv.values())
    if s<0.15 or s*e.get('terr_px',0)<60: r['P_threat']='Hidden (river/label)'
    else:
        top=max(tv,key=tv.get); share=tv[top]/s
        r['P_threat']=top if share>=0.75 else f'Mixed: '+'/'.join(f'{k} {v/s:.0%}' for k,v in sorted(tv.items(),key=lambda z:-z[1]) if v/s>=0.1)
        r['P_threat_share']=round(share,3)
    lv={"Capital":e['L_Capital'],"Industrial area":e['L_Industrial area'],"City":e['L_City'],"Reservoir":e['L_Reservoir'],
        "Forest":e['L_Forest'],"River":e['L_River'],"Rural area":e['L_Rural grey'],"Mountain/Airport grey-blue":e['L_Grey-blue (Mountain shading / Airport)']}
    VAL={"Capital":3300,"Industrial area":2300,"Bridge":2100,"City":1600,"Reservoir":1600,"Airport":1200,"Rural area":200,"Forest":100,"Mountain/Airport grey-blue":50,"Mountain":50,"River":0}
    present={k:v for k,v in lv.items() if v>=0.03}
    dom=max(lv,key=lv.get) if sum(lv.values())>0 else ''
    r['P_land_dominant']=dom; r['P_land_dom_share']=round(lv[dom],3) if dom else 0
    r['P_land_present']='; '.join(f'{k} {v:.0%}' for k,v in sorted(present.items(),key=lambda z:-z[1]))
    hv=max(present,key=lambda k:VAL[k]) if present else ''
    r['P_land_highest_present']=hv
    if bp>=40: r['P_land_highest_present']='Bridge'
    r['P_contour_px']=int(e['contour_px'])
    r['P_contour']='Yes' if e['contour_px']>=10 else ('Trace' if e['contour_px']>0 else 'No')
    r['P_terr_px_inset']=int(e['terr_px'])
    out.append(r)
P=pd.DataFrame(out); P.to_csv('pixel_classification.csv',index=False)
A=pd.read_csv('../../EWC26_Stage3_Atlas_512_v3_ORIGINAL.csv').set_index('Region')
M=P.set_index('Region').join(A[['FINAL Country inclusion','FINAL Land type','FINAL Threat zone','FINAL Mountain contours','Named asset / special feature (draft, preserved)']])
M.to_csv('pixel_vs_atlas.csv')
d1=M[M.P_inclusion!=M['FINAL Country inclusion']]; print('INCLUSION mismatches',len(d1)); print(d1[['P_inclusion','FINAL Country inclusion','poly_frac','terr_px_full']].to_string())
