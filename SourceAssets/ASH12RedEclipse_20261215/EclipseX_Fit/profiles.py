"""Compare both game skins in the same character animation frame. Exclude hands, add-ons and the magazine."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'EclipseX_R3'))
from source import src, np, Vector, bpy
W=D.parents[2]/'Work/ASH12EclipseX_Fit_20261215'
P=Path(sys.argv[sys.argv.index('--')+1])
o,arm,c=src()
def region(o,p):
    return [o.name,len(p),p.min(0).round(1).tolist(),p.max(0).round(1).tolist()]
def read(o,p):
    o.data.calc_loop_triangles()
    t=np.empty(len(o.data.loop_triangles)*3,dtype='i')
    o.data.loop_triangles.foreach_get('vertices',t)
    return p[t.reshape(-1,3)]
base=read(o,c)
print('factory',region(o,c))
bpy.ops.wm.open_mainfile(filepath=str(P/'EclipseMotion.blend'),load_ui=False)
mesh=[]
stats=[]
for obj in bpy.context.scene.objects:
 if not obj.get('atlas'):continue
 pos=np.empty(len(obj.data.vertices)*3,dtype=np.float32);obj.data.vertices.foreach_get('co',pos)
 p=pos.reshape(-1,3)*1000
 stats.append(region(obj,p))
 if obj.name[:2] in ('01','02','03','04','05','06','08','00'):mesh.append(read(obj,p))
for r in sorted(stats):print(*r)
skin=np.concatenate(mesh)
def width_profile(t):
 # Intersect both sides at fixed height in the illustration frame. Use surfaces, not counts of vertices.
 rows=[]
 for z in [-44.,-56.,-68.,-80.,-92.,-104.,-116.,-128.]:
  q=t[(t[:,:,2].min(1)<=z)&(t[:,:,2].max(1)>z)]
  e=np.concatenate([q[:,[0,1]],q[:,[1,2]],q[:,[2,0]]])
  e=e[(e[:,0,2]>z)!=(e[:,1,2]>z)]
  a,b=e[:,0],e[:,1]
  seg=(a+(b-a)*((z-a[:,2])/(b[:,2]-a[:,2]))[:,None])
  row=[]
  for x in range(-234,347,4):
   yy=[]
   for t0 in q[(q[:,:,0].min(1)<=x)&(q[:,:,0].max(1)>x)]:
    M=np.stack([t0[1]-t0[0],t0[2]-t0[0]],axis=1)[[0,2]]
    if abs(np.linalg.det(M))<.0000001:continue
    u,v=np.linalg.solve(M,[x-t0[0,0],z-t0[0,2]])
    if min(u,v,1-u-v)>-1.e-5:yy.append(t0[0,1]+u*(t0[1,1]-t0[0,1])+v*(t0[2,1]-t0[0,1]))
   row.append(float(max(yy)-min(yy)) if len(yy)>1 else 0.)
  rows.append(row)
 return np.array(rows)
a,b=width_profile(base),width_profile(skin)
xs=np.arange(-234,347,4)
summary={}
for k,x0,x1 in [('back',-234,-178),('halo',-173,-55),('body',-55,160),('front',162,337)]:
 m=((xs>=x0)&(xs<x1))[None,:]&(a>22)&(b>22)
 bands=[np.percentile(t[m],[50,85,97]).round(2).tolist() for t in [a,b]]
 rate=np.percentile(a[m]/b[m],[25,50,75]).round(3)
 print(k,m.sum(),bands,rate)
 summary[k]=dict(samples=int(m.sum()),medianRatio=float(rate[1]),widthPercentiles=bands)
(W/'sections.json').write_text(json.dumps(dict(profiles=summary,parts=stats,reference=a.tolist(),motion=b.tolist())))
