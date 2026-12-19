"""Build continuous projection charts on broad planes. Interlock their actual silhouettes in two sheets."""
from pathlib import Path
import numpy as np, cv2, json, math, time, os
from numba import njit
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
import shapely as sh
out=Path(__file__).resolve().parents[2]/'Work'/Path(__file__).parent.name
q=np.load(out/'geometry.npz')
verts=q['vertices']
faces=q['faces']
idx=np.repeat(np.arange(len(q['counts'])),q['counts'])
labels=q['labels']
sets=q['sets'][idx]
tri=verts[faces]
cross=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
ax=np.argmax(np.abs(cross),1)
ax+=3*(cross[np.arange(len(ax)),ax]<0)
edge=np.sort(faces[:,[[0,1],[1,2],[2,0]]],axis=2).reshape((-1,2))
pair=np.argsort(edge[:,0]*int(len(verts))+edge[:,1]).reshape(-1,2)
assert (edge[pair[:,0]]==edge[pair[:,1]]).all()
f0,f1=(pair//3).T
same=ax[f0]==ax[f1]
count,comp=connected_components(coo_matrix((np.ones(same.sum()),(f0[same],f1[same])),shape=(len(faces),)*2),directed=False)
def polarea(uv):
    u=uv[:,1]-uv[:,0]
    v=uv[:,2]-uv[:,0]
    return (u[:,0]*v[:,1]-v[:,0]*u[:,1])*.5
def groups():
    for g in np.split(comp.argsort(),np.cumsum(np.bincount(comp))[:-1]):
        a=ax[g[0]]
        coords=tri[g][:,:,[((a+1)%3),((a+2)%3)]].copy()
        if a>=3:coords[:,:,0]*=-1
        # split any folds in a long curved patch
        if len(g)>2:
            polys=sh.polygons(coords)
            i,j=sh.STRtree(polys).query(polys)
            sel=i<j
            i,j=i[sel],j[sel]
            overlap=sh.area(sh.intersection(polys[i],polys[j]))>1e-8
            if overlap.any():
                skip=np.unique(j[overlap])
                for z in skip: yield g[z:z+1],coords[z:z+1]
                coords=np.delete(coords,skip,0);g=np.delete(g,skip)
        yield g,coords
charts=[[],[]]
for g,coords in groups():
    name=labels[idx[g[0]]]
    a=sets[g[0]]
    points=coords.reshape(-1,2)
    rect=cv2.minAreaRect(points.astype('f'))
    ang=math.radians(rect[2])
    init=np.ptp(points,axis=0)
    if np.prod(rect[1])<np.prod(init)*.93:
        coords=coords@np.array([[math.cos(ang),-math.sin(ang)],[math.sin(ang),math.cos(ang)]])
    coords-=coords.min(axis=(0,1))
    size=coords.max(axis=(0,1))
    # Let the inlay and emblem carry the finest grain. Hidden backs receive less area.
    fac=1.0
    if name.startswith('05.05'):fac=1.33
    if name.startswith('05.') and name[:5] in ['05.01','05.02','05.03','05.04','05.05'] and ax[g[0]]==(1 if tri[g,0,1].mean()<0 else 4):fac=.52
    if name.startswith('01.02'):fac=1.18
    if name.startswith(('02.10','01.07','01.04','01.08')):fac=.76
    if name.startswith('04.01'):fac=.86
    # Scale the tiny charts to preserve enough pixels for baking
    fac=max(fac,min(3.,1.12/max(.001,size.min())))
    coords*=fac
    size*=fac
    charts[a].append((g,coords,polarea(coords).sum(),size))
print('CHARTS',list(map(len,charts)),flush=True)

@njit
def try_place(board,spans,h,w,limit,step):
    # board keeps the end of each occupied horizontal run
    N=board.shape[0]
    y=0
    while y<=min(N-h,limit-h):
        x=0
        while x<=N-w:
            advance=0
            for row,x0,x1 in spans:
                k=x+x0
                while k<=x+x1:
                    last=board[y+row,k]
                    if last:
                        advance=last-x0-x
                        break
                    k+=1
                if advance:break
            if not advance:return x,y
            x+=advance
        y+=step
    return -1,-1
@njit
def draw(board,mask,x,y):
    h,w=mask.shape
    for j in range(h):
        for i in range(w):
            if mask[j,i]:board[j+y,i+x]=i+x+1
        start=x+w-1
        while start>=0 and (start>=x or board[j+y,start]):
            if board[j+y,start] and start+1<board.shape[1] and board[j+y,start+1]:
                board[j+y,start]=board[j+y,start+1]
            start-=1
@njit
def spanlist(mask):
    h,w=mask.shape
    spans=np.empty((mask.size,3),np.int32)
    m=0
    for j in range(h):
        i=0
        while i<w:
            if mask[j,i]:
                start=i
                while i<w and mask[j,i]:i+=1
                spans[m,0]=j;spans[m,1]=start;spans[m,2]=i-1
                m+=1
            else:i+=1
    return spans[:m].copy()
N=1536
def pack(ordered,scale):
    global N
    board=np.zeros((N,N),np.int32)
    result=[]
    for z,(g,coords,a,dims) in enumerate(ordered):
        if max(dims)*scale>N-4:return None
        # conservative coverage with a one-cell perimeter per chart
        scaled=coords*scale
        w,h=np.ceil(dims*scale).astype(int)+3
        flat=np.zeros((h,w),np.uint8)
        pts=np.rint(scaled).astype('i')+1
        cv2.fillPoly(flat,list(pts),1)
        cv2.polylines(flat,list(pts),True,1)
        flat=cv2.dilate(flat,np.ones((3,3),np.uint8))
        best=None;limit=N
        variants=[0,1,2,3] if z<65 else [0,1]
        if h>w:variants=[(v+1)%4 for v in variants]
        for r in variants:
            mask=np.ascontiguousarray(np.rot90(flat,-r))
            spans=spanlist(mask)
            spans=spans[np.argsort(spans[:,0],kind='stable')]
            H,W=mask.shape
            if H>limit:continue
            # prioritise early rows so conflicts skip long occupied areas
            x,y=try_place(board,spans,H,W,limit,1)
            if x>=0 and (best is None or (y+H,x)<(limit,best[1])):
                best=r,x,y,mask;limit=y+H
        if best is None:return None
        r,x,y,mask=best
        draw(board,mask,x,y)
        u=scaled+1
        for unused in range(r):
            u=np.stack((h-1-u[:,:,1],u[:,:,0]),axis=-1)
            h,w=w,h
        result.append((g,(u+[x+.5,y+.5])/N))
    return result
uv=np.empty((len(faces),3,2))
report=[]
for a in range(2):
    ch=charts[a]
    total=sum(k[2] for k in ch)
    longest=max(k[3].max() for k in ch)
    best=0.
    for mode in [0,1]:
        ch.sort(key=lambda e:e[3].max()**(1.6 if not mode else 1.25)*e[3].min()**(.4 if not mode else .75),reverse=True)
        lo=max(best,0.40);hi=min(.92,total*((N-4)/N/longest)**2)
        if hi<=lo:continue
        for t in range(6):
            m=(lo+hi)*.5
            r=pack(ch,N*math.sqrt(m/total))
            print('Pack',a,mode,round(m,4),bool(r),flush=True)
            if r:
                best=lo=m
                rows=r
            else:hi=m
    assert best
    image=np.full((2048,2048,3),18,np.uint8)
    for j,(g,c) in enumerate(rows):
        uv[g]=c
        pts=(c*2048).astype('i')
        color=(160+j*19%70,105+j*71%110,90+j*37%85)
        cv2.fillPoly(image,list(pts),color)
    cv2.imwrite(str(out/'Review'/('UV_%s.png'%'AB'[a])),image[::-1])
    layer=uv[sets==a].astype('f').astype('d')
    signed=polarea(layer)
    pol=sh.polygons(layer)
    ii,jj=sh.STRtree(pol).query(pol)
    sel=ii<jj
    common=sh.area(sh.intersection(pol[ii[sel]],pol[jj[sel]]))*4096**2
    report.append(dict(atlas='AB'[a],charts=len(ch),coverage=round(float(signed.sum()),6),min_uv=float(layer.min()),max_uv=float(layer.max()),inverted_or_flat=int(np.sum(signed<=0)),overlap_px2=float(common.sum()),overlapping=int((common>.0001).sum())))
    print('FINAL',report[-1],flush=True)
np.save(out/'uv.npy',uv)
(out/'UV.json').write_text(json.dumps(report,indent=2))
