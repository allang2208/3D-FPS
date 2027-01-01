"""Screen actual world-space skinned hand edges against garment panels, not visibility flags.
The result is a line/surface crossing, not a penetration depth. Sleeve contact is labelled separately.
"""
from pathlib import Path
import numpy as np
import csv,sys,collections,json
from numba import njit
ROOT=Path(__file__).resolve().parents[3]
BASE=ROOT/'Work/MinerDetailAudit_20270101'
@njit
def crossing(h,edges,v,tri):
    # 4 cm buckets around hands, sparse face insertion by AABB before segment/triangle test.
    low=np.full(3,1e20);hi=-low
    for e in edges:
        for a in e:
            for j in range(3):
                low[j]=min(low[j],h[a,j])
                hi[j]=max(hi[j],h[a,j])
    n=np.floor((hi-low)/4.).astype(np.int32)+1
    if np.prod(n)>2000000:raise ValueError('Pose span outside worker')
    head=np.full(n[0]*n[1]*n[2],-1,np.int32)
    # Body arm surface is small relative to the outfit.
    link=np.empty((len(tri)*12+100,2),np.int32)
    def cell(x,y,z):return (x*n[1]+y)*n[2]+z
    cursor=0;loi=np.empty(3,np.int32);hii=np.empty(3,np.int32)
    for t in range(len(tri)):
        a,b,c=tri[t,1],tri[t,2],tri[t,3]
        ok=True
        for j in range(3):
            left=min(v[a,j],v[b,j],v[c,j]);right=max(v[a,j],v[b,j],v[c,j])
            if left>hi[j] or right<low[j]:
                ok=False;break
            loi[j]=max(0,int((left-low[j])*.25))
            hii[j]=min(n[j]-1,int((right-low[j])*.25))
        if not ok:continue
        for x in range(loi[0],hii[0]+1):
            for y in range(loi[1],hii[1]+1):
                for z in range(loi[2],hii[2]+1):
                    i=cell(x,y,z)
                    if cursor>=len(link):raise ValueError('Too many faces')
                    link[cursor,0]=head[i];link[cursor,1]=t;head[i]=cursor;cursor+=1
    seen=np.full(len(tri),-1,np.int32)
    result=[]
    for e in range(len(edges)):
        a,b=edges[e]
        ox,oy,oz=h[a]
        dx=h[b,0]-ox;dy=h[b,1]-oy;dz=h[b,2]-oz
        for j in range(3):
            loi[j]=max(0,int((min(h[a,j],h[b,j])-low[j])*.25))
            hii[j]=min(n[j]-1,int((max(h[a,j],h[b,j])-low[j])*.25))
        for x in range(loi[0],hii[0]+1):
            for y in range(loi[1],hii[1]+1):
                for z in range(loi[2],hii[2]+1):
                    elem=head[cell(x,y,z)]
                    while elem!=-1:
                        t=link[elem,1];elem=link[elem,0]
                        if seen[t]==e:continue
                        seen[t]=e
                        a1,a2,a3=tri[t,1],tri[t,2],tri[t,3]
                        ax,ay,az=v[a1]
                        bx=v[a2,0]-ax;by=v[a2,1]-ay;bz=v[a2,2]-az
                        cx=v[a3,0]-ax;cy=v[a3,1]-ay;cz=v[a3,2]-az
                        px=dy*cz-dz*cy;py=dz*cx-dx*cz;pz=dx*cy-dy*cx
                        det=bx*px+by*py+bz*pz
                        if abs(det)<1.e-8:continue
                        tx=ox-ax;ty=oy-ay;tz=oz-az
                        u=(tx*px+ty*py+tz*pz)/det
                        if u<0 or u>1:continue
                        qx=ty*bz-tz*by;qy=tz*bx-tx*bz;qz=tx*by-ty*bx
                        w=(dx*qx+dy*qy+dz*qz)/det
                        if w<0 or w+u>1:continue
                        p=(cx*qx+cy*qy+cz*qz)/det
                        if p<=.0001 or p>=.9999:continue
                        result.append((float(tri[t,0]),ox+dx*p,oy+dy*p,oz+dz*p))
    return result
def mesh(path):return np.fromfile(path,'<f4').reshape(-1,3).astype(np.float64)
def edge_list(tris):
    x=tris[:,1:]
    return np.unique(np.sort(np.concatenate((x[:,[0,1]],x[:,[1,2]],x[:,[2,0]])),axis=1),axis=0)
def measure(folder,role):
    d=folder/role/'Saved'/'MinerResults'
    if not (d/'Body.idx').exists():return
    top={p.stem:np.fromfile(p,'<u4').reshape(-1,4) for p in d.glob('*.idx')}
    pieces={i:edge_list(top['Body'][top['Body'][:,0]==i]) for i in (1,2)}
    details=[]
    for bp in sorted(d.glob('*_Body.xyz')):
        stage,sample,k,_=bp.stem.split('_')
        p=d/(bp.stem[:-4]+k+'.xyz')
        if not p.exists():continue
        suit=mesh(p);body=mesh(bp)
        if top[k][:,1:].max()>=len(suit) or top['Body'][:,1:].max()>=len(body):raise ValueError('Topology changed')
        # Calibrated seated transforms use floor as Z=0, top of stool 46 and table 76.6.
        a=dict(stage=int(stage),sample=int(sample),suit=k,sole=round(float(suit[:,2].min()),3))
        if stage=='11':
            y={'Artisan':-212,'Smith':0,'Carpenter':212}[k]
            legs=suit[np.unique(top[k][top[k][:,0]==1,1:])]
            above=legs[(legs[:,0]-3300)**2+(legs[:,1]-y)**2<14.0**2]
            if len(above):a['seat_delta']=round(float(above[:,2].min()-46),3)
        for group,title in ((1,'arm'),(2,'hand')):
            hits=crossing(body,pieces[group],suit,top[k])
            a[title]=len(hits)
            a[title+'_slots']=dict(collections.Counter(int(t[0]) for t in hits))
            if hits:
                coords=np.array(hits)[:,1:]
                a[title+'_center']=np.round(coords.mean(axis=0),2).tolist()
                a[title+'_extent']=np.round(np.ptp(coords,axis=0),2).tolist()
        details.append(a)
    (folder/'surface.json').write_text(json.dumps(details,indent=1),encoding='utf8')
    for s in sorted(set(r['stage'] for r in details)):
        print(s,[(k,len(rs),max((r['hand'] for r in rs),default=0),max((r['arm'] for r in rs),default=0)) for k in sorted(top) if k!='Body' for rs in [[r for r in details if r['stage']==s and r['suit']==k]]])
if __name__=='__main__':
    for name in sys.argv[1:]:
        d=BASE/name
        for role in ['guest','host']:measure(d,role)
