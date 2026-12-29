"""Read UE's installed LOD0 surfaces in the original HX10 design frame. Units: model mm."""
from pathlib import Path
import numpy as np,json,sys,os
from numba import njit
base=Path(__file__).resolve().parents[4]
work=base/'Work/HX10_Stepped_20261228'
inputs=work/'Inputs'
cases=json.loads((work/'cases.json').read_text('utf8'))
frames=json.loads((inputs/'frames.json').read_text())
def readmesh(file,frame):
    data=file.read_bytes()
    count,size=np.frombuffer(data,dtype='<i4',count=2)
    p=np.frombuffer(data,'<f4',count=int(count)*3,offset=8).reshape(-1,3)
    f=np.frombuffer(data,'<i4',count=size,offset=8+12*int(count)).reshape(-1,3)
    return ((p-frame['T'])@np.array(frame['R'])/frame['scale']).astype('f'),f
def bundle(key,which):
    folder=work/which/key
    lines=(folder/'assembly.txt').read_text(encoding='utf-8-sig').splitlines()
    kind=lines[1].split('.')[-1].split('SM_HX10_')[-1]
    source=kind.split('_R5')[0]
    return folder,lines,kind,source
def meshes(key,which):
    folder,lines,kind,source=bundle(key,which)
    for line in ['host.bin '+lines[0]]+[q for q in lines[2:] if '.bin ' in q]:
        path,name=line.split(' ',1)
        p,f=readmesh(folder/path,frames[source]);yield path,name,p,f
@njit
def paint(p,f,zbuf,x0,y0,dx,floor,ceil):
    for tri in f:
        a,b,c=tri
        x1,y1,z1=p[a];x2,y2,z2=p[b];x3,y3,z3=p[c]
        if max(z1,z2,z3)<floor or min(z1,z2,z3)>ceil:continue
        i0=max(0,int(np.ceil((min(x1,x2,x3)-x0)/dx)))
        i1=min(zbuf.shape[0]-1,int((max(x1,x2,x3)-x0)/dx))
        j0=max(0,int(np.ceil((min(y1,y2,y3)-y0)/dx)))
        j1=min(zbuf.shape[1]-1,int((max(y1,y2,y3)-y0)/dx))
        if i1<i0 or j1<j0:continue
        u1=x2-x1;v1=y2-y1;u2=x3-x1;v2=y3-y1
        det=u1*v2-u2*v1
        if abs(det)<1.e-10:continue
        for i in range(i0,i1+1):
            x=i*dx+x0-x1
            for j in range(j0,j1+1):
                y=j*dx+y0-y1
                u=(v2*x-u2*y)/det;v=(u1*y-v1*x)/det
                if min(u,v)<-1.e-6 or u+v>1.000001:continue
                h=z1+u*(z2-z1)+v*(z3-z1)
                if h<=ceil and h>=floor and h>zbuf[i,j]:zbuf[i,j]=h
def height(parts):
    mat=np.full((601,241),-99.,'f')
    for p,f in parts:paint(p,f,mat,-85.,-30.,.25,-42.,45.)
    return mat
X=np.arange(601)*.25-85.;Y=np.arange(241)*.25-30.
def survey(which):
    data={};report={}
    for k,case in cases.items():
        folder,lines,kind,key=bundle(k,which)
        frame=frames[key]
        parts=list(meshes(k,which))
        raw=height([(p,f) for _,_,p,f in parts])
        deck=raw.copy()
        if frame['has_bespoke_adapter']:
            with np.load(inputs/(key+'0.npz')) as ad:
                p=(ad['p']-frame['T'])@np.array(frame['R'])/frame['scale']
                paint(p,ad['f'],deck,-85.,-30.,.25,-42.,45.)
        data[k]=deck;data[k+'_raw']=raw
        q,tri=readmesh(folder/'optic.bin',frame)
        tags={line.split()[0]:[float(a) for a in line.split()[1:]] for line in lines[2:] if '.bin ' not in line}
        errors={s:round(float(np.linalg.norm(np.array(loc)*[10.,-10.,10.]-np.array(tags[s]))),5) for s,loc in frame['sockets_ue_cm'].items() if s in tags}
        row=report[k]=dict(**case,mesh=kind,skeleton=lines[0],path=lines[1],parts=[a[1] for a in parts[1:]],
                  sockets=tags,socket_err=errors,tris=len(tri),min=q.min(0).tolist(),max=q.max(0).tolist())
        def band(xa,xb,ya,yb):
            z=deck[(X>=xa)&(X<xb)][:,(np.abs(Y)>=ya)&(np.abs(Y)<yb)]
            return ' '.join('%5.1f'%v for v in (z.max(),np.median(z.max(1)),z.max(1).min()))
        print('%-20s %-17s %s | %s | %s | %s'%(k,kind,band(-64,-18,0,11),band(-18,42,0,11),band(42,48,0,11),band(-64,48,14,20)),flush=True)
    np.savez_compressed(work/(which+'_surface.npz'),**data)
    (work/(which+'_assembly.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
if __name__=='__main__':survey(sys.argv[1])
