"""Register only approved UV corner tie breaks against unchanged R23 connectivity."""
from bridge17 import *
from mesh16 import mesh
import numpy as np
UV=L/'stock_uv.npz'
def capture():
    q=LANCE/'R23_RailSeamPolish';prior=WORK/'AKM/StockTrial';alternate=prior.parent/'StockRoundoff'
    require(prior.resolve()==prior and prior.is_relative_to(WORK/'AKM')and not alternate.exists(),prior)
    patch={};m=baseline('AKM')
    for state in ('Exterior','OpticClear'):
        p=q/('AKM_RedRidge_R23_'+state+'.fbx');require(sha(p)==m[rel(p)]['sha256'],p)
        a,slots=mesh(p);b,slots2=mesh(prior/rel(p))
        def uv(t):return t['/LayerElementUV/UV'].reshape(-1,2)[t['/LayerElementUV/UVIndex']]
        require(slots==slots2 and all(np.array_equal(a[k0],b[k0])for k0 in ('/Vertices','/PolygonVertexIndex','/LayerElementMaterial/Materials')),state)
        ids=np.arange(len(uv(a)))
        patch[state+'_id']=ids.astype('i4')
        patch[state+'_val']=uv(a)[ids].astype('f4')
        topo=a['/PolygonVertexIndex'].reshape(-1,3).copy();topo[:,2]=-topo[:,2]-1
        patch[state+'_topo']=np.frombuffer(hashlib.sha256(topo.astype('<i4').tobytes()).digest(),dtype='uint8')
        print(state,len(ids))
    out=plan('AKM')/rel(UV)
    old=prior/rel(UV)
    require(out.resolve()==out and old.is_file()and sha(out)==sha(old),out)
    np.savez_compressed(out,**patch)
    prior.rename(alternate)
    # UV export hook is already part of the staged stock_export.py.
def check_output(label):
    b=WORK/'AKM'/label;q=LANCE/'R23_RailSeamPolish'
    x=load(q/'R23_SurfaceReady.json');y=load(b/rel(q)/'R23_SurfaceReady.json')
    require({k:v for k,v in x.items()if k!='source'}=={k:v for k,v in y.items()if k!='source'},label)
    evidence={}
    for ref in (q/'AKM_RedRidge_R23_Exterior.fbx',q/'AKM_RedRidge_R23_OpticClear.fbx'):
        a,m=mesh(ref);z,n=mesh(b/rel(ref))
        require(m==n and set(a)==set(z),ref)
        def values(t):return t['/LayerElementUV/UV'].reshape(-1,2)[t['/LayerElementUV/UVIndex']]
        diff=float(np.abs(values(a)-values(z)).max())
        require(diff<1e-6,(ref,diff))
        for attr,v in a.items():
            if 'UV'in attr:continue
            if 'Tangent'in attr or 'Binormal'in attr:
                err=np.max(abs(v-z[attr]));print(ref.name,attr,err,flush=True);require(err<1e-5,attr)
            else:require(np.array_equal(v,z[attr]),attr)
        evidence[ref.name]=dict(vertices=len(z['/Vertices'])//3,faces=len(z['/PolygonVertexIndex'])//3,slots=n)
    r=record('AKM')
    if label=='StockOfficial':require(load(r/'StockTrial.json')==evidence,'stock mismatch')
    dump(r/(label+'.json'),evidence)
if __name__=='__main__':
    if sys.argv[1]=='capture':capture()
    else:check_output(sys.argv[1])
