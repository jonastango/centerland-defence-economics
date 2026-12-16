"""Stage 3 / step 1: calibrate the 32x16 grid on the NATIVE embedded map rasters (2048x1005) extracted from the case-study PDF.
Method: (a) axis-label blob centroids (labels are baked into the raster) -> linear fit; (b) grid-line positions inside the country
(light lines) -> refine. Writes native_grid.json. Run: python3 -I s1_calibrate_native.py"""
import os, sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from paths import *

import json, numpy as np
from PIL import Image
from scipy import ndimage as ndi
RAW=RAW; OUT=WORK
res={}
for k,(rgbf,alf) in {"p15":("p15-002.png","p15-003.png"),"p18":("p18-002.png","p18-003.png")}.items():
    rgb=np.asarray(Image.open(RAW+rgbf).convert("RGB")).astype(int); al=np.asarray(Image.open(RAW+alf)).astype(int)
    H,W=al.shape
    # label blobs: opaque dark text outside polygon in top band (y<45) and left band (x<45)
    dark=(rgb.sum(2)<200)&(al>127)
    top=dark[0:36,:]; lab,n=ndi.label(ndi.binary_dilation(top,iterations=5))
    cx=sorted([ndi.center_of_mass(lab==i)[1] for i in range(1,n+1) if (lab==i).sum()>20]); 
    left=dark[:,0:38]; lab2,n2=ndi.label(ndi.binary_dilation(left,structure=np.ones((3,1)),iterations=6))
    cy=[ndi.center_of_mass(lab2==i)[0] for i in range(1,n2+1) if (lab2==i).sum()>20]
    res[k]=dict(n_col_blobs=len(cx),n_row_blobs=len(cy),cx=cx,cy=sorted(cy))
    print(k,"col blobs",len(cx),"row blobs",len(cy))
json.dump(res,open(OUT+"native_label_blobs.json","w"))
