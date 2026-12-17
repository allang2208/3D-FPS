"""Compare ROSELINE to the factory and Eclipse art in the shared game illustration frame."""
import bpy,numpy as np,json,sys
from pathlib import Path
root=Path(__file__).resolve().parents[3]
work=root/'Work/ASH12RoseLine_Slim_20261217'
old=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ASH12RoseLine_20261215/Hex_20261216')
ref=json.loads((root/'Work/ASH12EclipseX_Fit_20261215/comparison.json').read_text())
factory=np.array(ref['reference']);eclipse=np.array(ref['new'])
xs=np.arange(-234,347,4)
zs=np.arange(-44,-129,-12)
def section_mesh(filename):
 bpy.ops.wm.open_mainfile(filepath=str(filename),load_ui=False)
 tris=[];objects={}
 for o in sorted(bpy.context.scene.objects,key=lambda o:o.name):
  if not o.get('atlas') and o.name!='Fit. Native side • restored':continue
  mesh=o.data;mesh.calc_loop_triangles()
  points=np.empty(len(mesh.vertices)*3,np.float32);mesh.vertices.foreach_get('co',points)
  p=points.reshape(-1,3).astype('f8')*1000.
  tri=np.empty(3*len(mesh.loop_triangles),np.int32)
  mesh.loop_triangles.foreach_get('vertices',tri)
  keys=[k.name for k in mesh.shape_keys.key_blocks] if mesh.shape_keys else []
  data={'min':p.min(0).round(2).tolist(),'max':p.max(0).round(2).tolist(),'vertices':len(p),'keys':keys,'socket':o.get('socket','')}
  objects[o.name]=data
  print(o.name,data['min'],data['max'],keys)
  if o.get('atlas') and o.name.split()[0] not in ('09','15a'):tris.append(p[tri.reshape(-1,3)])
 return np.concatenate(tris),objects
def profile(tris):
 out=np.zeros_like(factory)
 for i,z in enumerate(zs):
  q=tris[(tris[:,:,2].min(1)<=z)&(tris[:,:,2].max(1)>z)]
  lo=q[:,:,0].min(1);hi=q[:,:,0].max(1)
  for j,x in enumerate(xs):
   t=q[(lo<=x)&(hi>x)]
   a=t[:,0];b=t[:,1]-a;c=t[:,2]-a
   det=b[:,0]*c[:,2]-b[:,2]*c[:,0]
   keep=abs(det)>1.e-7
   a,b,c,det=a[keep],b[keep],c[keep],det[keep]
   u=((x-a[:,0])*c[:,2]-(z-a[:,2])*c[:,0])/det
   v=(b[:,0]*(z-a[:,2])-b[:,2]*(x-a[:,0]))/det
   valid=(u>=-1.e-5)&(v>=-1.e-5)&(u+v<=1.00001)
   y=(a[:,1]+u*b[:,1]+v*c[:,1])[valid]
   if len(y)>1:out[i,j]=np.ptp(y)
 return out
if __name__=='__main__':
 after='after' in sys.argv
 T,objects=section_mesh(work/'Package/ASH12_RoseLine_Slim_Studio.blend' if after else old/'ASH12_RoseLine_Hex_Studio.blend')
 widths=profile(T)
 rows={}
 for key,start,end in [('rear',-234,-178),('window',-173,-55),('center',-55,160),('front',162,337)]:
  mask=((xs>=start)&(xs<end))[None,:]&(factory>22)&(eclipse>22)&(widths>22)
  a,b,c=[np.percentile(w[mask],[50,85,97]) for w in (factory,eclipse,widths)]
  row={'samples':int(mask.sum()),'eclipse_index':(100*b/a).round(2).tolist(),'rose_index':(100*c/a).round(2).tolist(),'ratio_to_eclipse':round(c[0]/b[0],4)}
  rows[key]=row
  print(key,row)
 (work/'Records'/('after.json' if after else 'before.json')).write_text(json.dumps(dict(rows=rows,parts=objects,profile=widths.round(4).tolist()),indent=2))
