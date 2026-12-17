import numpy as np, pandas as pd
exec(open('pixel_verify.py').read().split("rows=[]")[0])
poly=np.load('poly.npy')
A=pd.read_csv('../../EWC26_Stage3_Atlas_512_v3_ORIGINAL.csv').set_index('Region')
rows=[]
for rj in range(1,17):
  for ci in range(32):
    reg=f'{COLS[ci]}{rj}'; x0,x1,y0,y1=box(ci,rj)
    X0,X1,Y0,Y1=max(int(np.floor(x0)),0),min(int(np.ceil(x1)),W),max(int(np.floor(y0)),0),min(int(np.ceil(y1)),H)
    pf=poly[Y0:Y1,X0:X1].mean() if X1>X0 and Y1>Y0 else 0
    s=(slice(max(int(np.ceil(y0+1.5)),0),min(int(y1-1.5),H)),slice(max(int(np.ceil(x0+1.5)),0),min(int(x1-1.5),W)))
    tp=int(terr[s].sum()) if s[0].stop>s[0].start and s[1].stop>s[1].start else 0
    rows.append(dict(Region=reg,poly_frac_full=round(float(pf),4),fill_px_beyond_gridline=tp))
pd.DataFrame(rows).set_index('Region').join(A[['FINAL Country inclusion']]).to_csv('inclusion_evidence.csv')
