"""Independent per-cell pixel evidence for the 512-cell atlas.
Independent of the Stage 3 pipeline: own grid calibration (calib.json, gridlines detected in
the raster), own palette (legend swatches sampled from the page render), own territory test
(threat-map fill), and contour detection by cross-map differencing (lines present on p15 but
absent on p18 at the same pixel)."""
import numpy as np, json, pandas as pd
from PIL import Image
from scipy import ndimage as ndi
COLS=[*"ABCDEFGHIJKLMNOPQRSTUVWXYZ","AA","AB","AC","AD","AE","AF"]
cal=json.load(open('calib.json'))['p15']
SX,OX=cal['x_fit']['step'],cal['x_fit']['offset']; SY,OY=cal['y_fit']['step'],cal['y_fit']['offset']
def box(ci,rj):  # ci 0-based col, rj 1-based row
    return OX+(ci-1)*SX, OX+ci*SX, OY+(rj-2)*SY, OY+(rj-1)*SY
L=np.asarray(Image.open('p15-002.png').convert('RGB')).astype(int)
T=np.asarray(Image.open('p18-002.png').convert('RGB')).astype(int)
AL=np.asarray(Image.open('p15-003.png')); AT=np.asarray(Image.open('p18-003.png'))
H,W,_=L.shape
THREAT={"Very Low":(221,228,215),"Low":(233,218,160),"Medium":(230,174,109),"High":(215,115,71),"Very High":(175,48,41),"River":(74,134,208)}
def nearest(img,pal,thr):
    keys=list(pal); P=np.array([pal[k] for k in keys])
    d=np.sqrt(((img[...,None,:]-P[None,None])**2).sum(-1)); i=d.argmin(-1); m=d.min(-1)
    lab=np.where(m<=thr,i,-1); return lab,keys
tl,tkeys=nearest(T,THREAT,32)
terr=(tl>=0)&(AT>250)
# land classes on p15
R,G,B=L[...,0],L[...,1],L[...,2]
LAND={"Capital":(200,160,36),"Industrial area":(84,80,72),"Bridge":(216,152,76),"City":(216,204,176),
      "Reservoir":(28,76,152),"Forest":(108,136,96),"River":(72,132,208)}
ll,lkeys=nearest(L,LAND,28)
lab=np.full(L.shape[:2],'',dtype=object)
for i,k in enumerate(lkeys): lab[ll==i]=k
grey=(abs(R-G)<6)&(abs(G-B)<7)&(R>=118)&(R<=152)
greyblue=(B-R>=7)&(R>=138)&(R<=200)&(B>=150)&(G>=R)
lab[(lab=='')&grey]='Rural grey'
lab[(lab=='')&greyblue]='Grey-blue (Mountain shading / Airport)'
# contours: navy dark on p15 where p18 shows ordinary fill (not a label/icon/border)
navy=(L.max(2)<135)&(B-R>=12)&(AL>250)
p18fill=(tl>=0)
cont=navy&p18fill
lbl,n=ndi.label(cont,structure=np.ones((3,3)))
sizes=ndi.sum(cont,lbl,range(1,n+1)); keep=np.isin(lbl,np.where(sizes>=8)[0]+1)
cont=keep
rows=[]
for rj in range(1,17):
    for ci in range(32):
        x0,x1,y0,y1=box(ci,rj)
        X0,X1,Y0,Y1=int(np.ceil(x0+3)),int(np.floor(x1-3)),int(np.ceil(y0+3)),int(np.floor(y1-3))
        X0,Y0=max(X0,0),max(Y0,0); X1,Y1=min(X1,W),min(Y1,H)
        r={'Region':f'{COLS[ci]}{rj}'}
        if X1<=X0 or Y1<=Y0:
            r.update(terr_px=0); rows.append(r); continue
        t=terr[Y0:Y1,X0:X1]; area=t.size
        r['cell_px']=area; r['terr_px']=int(t.sum()); r['terr_frac']=round(t.sum()/area,4)
        tt=tl[Y0:Y1,X0:X1][t]
        for i,k in enumerate(tkeys): r['T_'+k]=round(float((tt==i).mean()) if t.sum() else 0,4)
        lc=lab[Y0:Y1,X0:X1][t & ~cont[Y0:Y1,X0:X1]]
        cats=["Capital","Industrial area","Bridge","City","Reservoir","Forest","River","Rural grey","Grey-blue (Mountain shading / Airport)"]
        for k in cats: r['L_'+k]=round(float((lc==k).mean()) if lc.size else 0,4)
        r['L_unclassified']=round(float((lc=='').mean()) if lc.size else 0,4)
        r['contour_px']=int(cont[Y0:Y1,X0:X1].sum())
        sub=L[Y0:Y1,X0:X1][t & ~cont[Y0:Y1,X0:X1]]
        r['land_rgb_std']=round(float(sub.std(0).mean()),1) if sub.size else None
        r['mean_B_minus_R']=round(float((sub[:,2]-sub[:,0]).mean()),1) if sub.size else None
        rows.append(r)
df=pd.DataFrame(rows); df.to_csv('pixel_evidence.csv',index=False)
np.save('contour_mask.npy',cont); np.save('terr_mask.npy',terr)
print(df.describe().T[['mean','max']].round(3).to_string())
