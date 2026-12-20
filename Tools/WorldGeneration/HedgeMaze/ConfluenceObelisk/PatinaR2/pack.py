"""Four rectangular UV0 atlases + a disjoint UV1 quilt. Metric island bounds with mip gutters."""
from pathlib import Path
import numpy as np, sys, json
from numba import njit
cache=Path(sys.argv[1])
root=Path(sys.argv[2])
meta=json.loads((cache/'charts.json').read_text(encoding='utf8'))
C=meta['charts'];sheets=['Shaft','Plinth','Bronze','Relic']
D=4096;pad=6
@njit(cache=False)
def seat(dims,order,mode):
    xend=2048
    top=np.zeros(xend,dtype=np.int32)
    boxes=np.zeros((len(order),5),dtype=np.int32)
    q=np.zeros(xend+1,dtype=np.int32)
    integ=np.zeros(xend+1,dtype=np.int32)
    for idx in order:
        best=1.e19;opt=-1
        for i in range(xend):integ[i+1]=integ[i]+top[i]
        for swap in (0,1):
            w,h=dims[idx,swap],dims[idx,1-swap]
            if swap and w==h:continue
            st=0;ed=0
            for k in range(xend):
                while ed>st and top[q[ed-1]]<=top[k]:ed-=1
                q[ed]=k;ed+=1
                x=k-w+1
                if x<0:continue
                while st<ed and q[st]<x:st+=1
                y=top[q[st]]
                if y+h>xend:continue
                buried=y*w-(integ[x+w]-integ[x])
                score=y+(mode%3)*.28*h+(.24+mode//3*1.36)*buried/w+x*.002
                if score<best:
                    best=score;opt=x;xx=x;yy=y;ww=w;hh=h;r=swap
        if opt==-1:return boxes,False
        top[xx:xx+ww]=yy+hh
        boxes[idx,0]=xx;boxes[idx,1]=yy;boxes[idx,2]=ww;boxes[idx,3]=hh;boxes[idx,4]=r
    return boxes,True
def optimize(d):
    target=D/np.sqrt((d[:,0]*d[:,1]).sum())
    best=-1
    for m in range(9):
        a=d.max(axis=1);b=d.min(axis=1)
        key=[a,a+.32*b,a*.78+b*.22,a*b**.11,a,a+.45*b,a+.02*b,a+.55*b,a*b**.32][m]
        order=np.argsort(-key,kind='stable')
        lo,hi=.48*target,1.11*target
        for _ in range(10):
            s=(lo+hi)*.5
            dm=np.ceil((np.maximum(7,d*s)+2*pad)*.5).astype('i').clip(10,2048)
            boxes,ok=seat(dm,order,m)
            if ok:
                lo=s
                value=np.prod(boxes[:,2:4]*2-2*pad,axis=1).sum()
                if value>best:best=value;result=boxes.copy();scale=s
            else:hi=s
    box=result.copy();box[:,:4]*=2
    # Expand into unused border strips without reducing filtering space.
    extent=(box[:,:2]+box[:,2:4]).max(0)
    for i in range(2):
        s=D/extent[i]
        start=np.rint(box[:,i]*s);stop=np.rint((box[:,i]+box[:,i+2])*s)
        box[:,i]=start;box[:,i+2]=stop-start
    for i in np.argsort(-np.prod(box[:,2:4],axis=1)):
        for a in [0,1]:
            x,y,w,h=box[i,a],box[i,1-a],box[i,2+a],box[i,3-a]
            adj=box[(box[:,1-a]<y+h)&(box[:,1-a]+box[:,3-a]>y)]
            nexts=adj[adj[:,a]>=x+w,a]
            extra=min(int(w*.135),int(nexts.min(initial=D)-x-w))
            box[i,2+a]+=max(0,extra)
    return box,scale
stats={}
for index,s in enumerate(sheets):
    ref=[c for c in C if meta['groups'][c['group']]['sheet']==s]
    dims=np.array([[c['a'],c['b']] for c in ref])
    box,scale=optimize(dims)
    for c,(x,y,w,h,rot) in zip(ref,box.tolist()):
        c.update(x=x+pad,y=y+pad,width=w-2*pad,height=h-2*pad,rotate=rot,sheet=s)
    area=np.prod(box[:,2:4]-2*pad,axis=1).sum()
    stats[s]=dict(islands=len(ref),rectangle_area_pct=round(float(100*area/D**2),2),px_per_cm_reference=round(float(scale),2))
    print(s,stats[s],flush=True)
meta.update(sheets=sheets,resolution=D,gutter=pad,packing=stats)
(cache/'layout.json').write_text(json.dumps(meta,ensure_ascii=False),encoding='utf8')
(root/'Layout.json').write_text(json.dumps(meta,ensure_ascii=False,indent=1),encoding='utf8')
