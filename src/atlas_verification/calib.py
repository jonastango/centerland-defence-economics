# Independent grid calibration: locate the white grid lines directly in each raster.
import numpy as np
from PIL import Image
from scipy.signal import find_peaks
import json
out={}
for p in ['p15','p18']:
    a=np.asarray(Image.open(f'{p}-002.png').convert('RGB')).astype(int)
    al=np.asarray(Image.open(f'{p}-003.png'))
    # gridline pixels: bright (>215 on all channels), low saturation, inside visible map (alpha>0)
    mx=a.max(2); mn=a.min(2)
    wh=(mn>200)&((mx-mn)<25)&(al>200)
    colprof=wh.sum(0); rowprof=wh.sum(1)
    res={}
    for name,prof,lo in [('x',colprof,40),('y',rowprof,40)]:
        pk,_=find_peaks(prof,distance=40,prominence=prof.max()*0.15)
        res[name]=pk.tolist(); res[name+'_h']=prof[pk].tolist()
    # Fit evenly spaced lattice
    for name in 'xy':
        pk=np.array(res[name]); d=np.diff(pk)
        step=np.median(d); idx=np.round((pk-pk[0])/step); A=np.vstack([idx,np.ones_like(idx)]).T
        s,o=np.linalg.lstsq(A,pk,rcond=None)[0]; resid=pk-(A@[s,o])
        res[name+'_fit']=dict(step=float(s),offset=float(o),n=len(pk),max_resid=float(np.abs(resid).max()),first_idx=int(idx[0]),last_idx=int(idx[-1]))
    out[p]=res
    print(p,res['x_fit'],res['y_fit']); print(' x',res['x']); print(' y',res['y'])
json.dump(out,open('calib.json','w'),indent=1)
