import numpy as np, pandas as pd
exec(open('pixel_verify.py').read().split("rows=[]")[0])
# exclude peak labels: remove contour-mask components that touch black text (peak triangles/elevation text) bounding boxes
blackish=(L.max(2)<60)&(abs(L[...,2]-L[...,0])<12)
lab,n=ndi.label(cont,structure=np.ones((3,3)))
txt=ndi.binary_dilation(blackish,iterations=3)
bad=np.unique(lab[txt&cont]); 
# only drop small components near text (contour lines are long)
sizes=ndi.sum(cont,lab,range(1,n+1))
drop=[b for b in bad if b>0 and sizes[b-1]<120]
c2=cont&~np.isin(lab,drop)
np.save('contour_mask_clean.npy',c2)
rows=[]
for rj in range(1,17):
  for ci in range(32):
    x0,x1,y0,y1=box(ci,rj)
    X0,X1,Y0,Y1=max(int(np.floor(x0)),0),min(int(np.ceil(x1)),W),max(int(np.floor(y0)),0),min(int(np.ceil(y1)),H)
    reg=f'{COLS[ci]}{rj}'
    if X1<=X0 or Y1<=Y0: rows.append(dict(Region=reg,contour_px_total=0,max_depth_px=0)); continue
    yy,xx=np.nonzero(c2[Y0:Y1,X0:X1]); xx=xx+X0+0.5; yy=yy+Y0+0.5
    if len(xx)==0: rows.append(dict(Region=reg,contour_px_total=0,max_depth_px=0)); continue
    depth=np.minimum.reduce([xx-x0,x1-xx,yy-y0,y1-yy])
    rows.append(dict(Region=reg,contour_px_total=int(len(xx)),max_depth_px=round(float(depth.max()),1),px_depth_ge4=int((depth>=4).sum())))
D=pd.DataFrame(rows); D.to_csv('contour_depth.csv',index=False)
A=pd.read_csv('../../EWC26_Stage3_Atlas_512_v3_ORIGINAL.csv').set_index('Region')
J=D.set_index('Region').join(A[['FINAL Country inclusion','FINAL Mountain contours','FINAL Land type']])
J=J[J['FINAL Country inclusion']!='Outside']
def cls(r):
    if r.max_depth_px>=4 and r.px_depth_ge4>=6: return 'Yes'
    if r.contour_px_total>0: return 'Marginal'
    return 'No'
J['V_contour']=J.apply(cls,axis=1)
print(pd.crosstab(J.V_contour,J['FINAL Mountain contours']))
print(J[(J.V_contour!=J['FINAL Mountain contours'])].to_string())
J.to_csv('contour_verdict.csv')
