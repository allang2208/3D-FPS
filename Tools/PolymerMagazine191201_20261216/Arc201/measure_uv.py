"""Compare area-weighted UV-to-surface anisotropy on both cases using UV0, excluding ammo."""
from pathlib import Path
import numpy as np, json, trimesh, hashlib
t=Path(__file__).resolve().parents[1]
root=t.parents[1]
w=root/'Work'/t.name
batch='Arc201_20261217'
def metrics(p,uv):
 e = p[:,1:]-p[:,:1]
 duv = (uv[:,1:]-uv[:,:1])*4096
 det=np.linalg.det(duv)
 live=(abs(det)>1e-7)
 tan=np.linalg.pinv(duv)@e
 s=np.linalg.svd(tan,compute_uv=False)
 area=np.linalg.norm(np.cross(e[:,0],e[:,1]),axis=1)*.5
 return area,det,np.divide(s[:,0],np.maximum(s[:,1],1e-18)),live
def pct(x,area):
 j=np.argsort(x);cum=np.cumsum(area[j]);return np.interp(np.array([.5,.9,.95,.99])*cum[-1],cum,x[j])

report={}
for size in ['Standard','Long']:
 for prefix,run in [('before','Surface201R2_20261217'),('after',batch)]:
  key='SM_Polymer_201_'+size
  a=np.load(w/run/(key+'.npz'))
  p=a['p'][a['f']].astype('d')*1502;uv=a['uv'].astype('d');ids=a['m']
  ar,det,r,ok=metrics(p,uv)
  print(size,prefix,'UV0 degenerate',sum(~ok),'zero area geom',sum(ar<1.e-7))
  mesh=trimesh.Trimesh(a['p'].astype('d')*1502,a['f'],process=False)
  turn=np.degrees(mesh.face_adjacency_angles)
  data=dict(faces=int(len(ids)),folds_over_140=int(np.sum(turn>140)),
     closed=bool(mesh.is_watertight),consistent=bool(mesh.is_winding_consistent),
     invalid_uv0=int(np.sum(~ok)),zero_area_faces=int(np.sum(ar<1.e-7)))
  print('  folds over 140 degrees:',data['folds_over_140'],'closed',data['closed'],'consistent',data['consistent'])
  for label,i in [('trim',0),('glass',1),('all shell',-1)]:
   f=(ids==i) if i>=0 else ids!=2
   dist=pct(r[f],ar[f]);high=100*ar[f&(r>5)].sum()/ar[f].sum()
   data[label]=dict(quantiles=dist.tolist(),over5_percent=float(high),over100_triangles=int(np.sum(f&(r>100))),degenerate=int(sum(f&~ok)))
   print(' ',label,'P50/90/95/99',np.round(dist,3),'5+:',round(high,4),'%','100+:',np.sum(f&(r>100)))
  report[size+'_'+prefix]=data
if __name__=='__main__':
 prev=json.loads((Path('F:/FPSGAMEData/ArtProduction')/t.name/'Surface201R2_20261217/Import/published.json').read_bytes())['paths']
 report['191_unchanged']={k:hashlib.sha256((root/'Content'/k).read_bytes()).hexdigest()==v for k,v in prev.items() if 'SM_Polymer_191_' in k}
 (w/batch/'RuntimeReview/uv.json').write_text(json.dumps(report,indent=2))
