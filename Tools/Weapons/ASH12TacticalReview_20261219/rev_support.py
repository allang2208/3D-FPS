"""Rasterize the bearing face over shell depths. Also measure how much of old teeth sit below the skin."""
from common import *
from profiles import field
import cv2
rev=w/'RailRevision';dst=out/'RailRevision'
reports={}
for k,d in json.loads((dst/'concept.json').read_text()).items():
    i=1 if k.startswith('EX') else 2;s=2 if k=='EX_R' else 1;sg=3-2*s
    z=np.load(rev/f'd{i}_{sg}.npz');Y=z['Y'];Z=z['Z'];X=z['x']
    mask=np.zeros(X.shape,np.uint8)
    cv2.fillPoly(mask,[np.rint((np.array(d['contact_polygon'])-np.array([Y[0],Z[0]]))*10).astype('i')],1)
    sel=cv2.erode(mask,np.ones((5,5),'uint8'))>0
    q=d['contact_x']-X[sel]
    r=dict(samples=len(q),supported=int((abs(q)<.001).sum()),range_mm=[round(float(q.min()),6),round(float(q.max()),6)])
    if k!='RL_Nose':
        v,t=fetch(f'{i}_laser_side{s}')
        if i==1 and s==2:v=v+[0.,0.,4.]
        yi=(Y>-25)&(Y<89);zi=(Z>-12)&(Z<18)
        cover=fetch('cover_'+str(i)+'_'+('laser' if i==1 else ''))
        existing=field(cover[0]*[sg,1,1],cover[1],Y[yi],Z[zi])
        rail=field(v*[sg,1.,1.],t,Y[yi],Z[zi])
        footprint=rail>-900
        r['prior_hidden_percent']=round(float(((rail<existing-.01)&footprint).sum()*100/footprint.sum()),2)
    reports[k]=r
    print(k,r)
(dst/'surfaces.json').write_text(json.dumps(reports,indent=2))
