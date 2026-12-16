"""Step 9: render every one of the 288 Stage-2-unreviewed cells (p15 above p18) with its final classification, for individual visual inspection."""
import os, sys, json; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import pandas as pd, cv2
W=WORK; D=pd.read_pickle(W+"final.pkl"); gap=json.load(open(W+"lists.json"))["gap288"]
P={p:load(p) for p in("p15","p18")}
AB={"Capital":"CAP","Industrial area":"IND","Bridge":"BRG","City":"CTY","Reservoir":"RES","Airport":"AIR","Rural area":"RUR","Forest":"FOR","Mountain":"MTN","River":"RIV",None:"-"}
TB={"Very Low":"VL","Low":"L","Medium":"M","High":"H","Very High":"VH",None:"-"}
def tile(r,S=118):
    col=[]
    for p in("p15","p18"):
        rgb,al=P[p]; ci,rj=parse(r); x0,x1,y0,y1=cell_box(p,ci,rj); px,py=x1-x0,y1-y0
        xa,xb,ya,yb=max(int(x0-.25*px),0),min(int(x1+.25*px),2048),max(int(y0-.25*py),0),min(int(y1+.25*py),1005)
        t=rgb[ya:yb,xa:xb].astype(np.uint8).copy(); t[al[ya:yb,xa:xb]<128]=(255,0,255)
        sx,sy=S/(xb-xa),S/(yb-ya); t=cv2.resize(t,(S,S),interpolation=cv2.INTER_AREA)
        cv2.rectangle(t,(int((x0-xa)*sx),int((y0-ya)*sy)),(int((x1-xa)*sx),int((y1-ya)*sy)),(0,255,255),1); col.append(t)
    x=D.loc[r]; lab=np.full((30,S,3),255,np.uint8)
    cv2.putText(lab,f"{r} {x.inclusion[:3]}",(2,12),cv2.FONT_HERSHEY_SIMPLEX,.4,(0,0,0),1)
    cv2.putText(lab,f"{AB.get(x.land,'?')} {TB.get(x.threat,'?')} c:{x.contour}",(2,26),cv2.FONT_HERSHEY_SIMPLEX,.4,(0,0,0),1)
    return np.vstack([lab]+col+[np.zeros((4,S,3),np.uint8)])
gap_in=[r for r in gap if D.loc[r,"inclusion"]!="Outside"]; gap_out=[r for r in gap if D.loc[r,"inclusion"]=="Outside"]
def sheets(lst,prefix,per=40,cols=10):
    names=[]
    for k in range(0,len(lst),per):
        ts=[tile(r) for r in lst[k:k+per]]
        while len(ts)%cols: ts.append(np.full_like(ts[0],80))
        img=np.vstack([np.hstack(ts[i:i+cols]) for i in range(0,len(ts),cols)]); n=f"{W}{prefix}_{k//per+1}.png"; Image.fromarray(img).save(n); names.append(n)
    return names
print(len(gap_in),len(gap_out)); print(sheets(gap_in,"S288in")); print(sheets(gap_out,"S288out",per=90,cols=15))
