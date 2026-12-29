"""Surface evaluation only; use the project arm mesh and corrective shape library."""
from transfer import *
import gzip
from PIL import Image,ImageDraw
sys.path.insert(0,str(here.parent/'ReloadArms_R6_20261229'))
import skin,match,report
from report import clearance
@lru_cache(None)
def body(tag):
 with gzip.open(match.work/(tag+'.json.gz'),'rt',encoding='utf8') as file:data=json.load(file)
 return np.array(data['points']),np.array(data['faces']),skin.follower(tag)[2]
@lru_cache(None)
def rims(tag):
 # Exact unpaired edges after welding UV boundaries.
 p,f,_=body(tag)
 _,vertices,weld=np.unique(p.round(3),axis=0,return_inverse=True,return_index=True)
 edges=weld[np.vstack([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]])]
 edge,count=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
 rim=vertices[np.unique(edge[count==1])]
 result=[]
 for side in 'lr':
  _,U,_,_,E,_,_,H=chain(side)
  s,v=bind[U,:3,3],bind[E,:3,3]
  fit=((p[rim]-s)@unit(v-s)<5.)&(p[rim,0]*(-1 if side=='l' else 1)>0)
  result.append(rim[fit])
 return result
def distance(points,side,tan=.76733,aspect=16/9):
 depth=-points[...,1]
 below=points[...,2]+depth*tan
 away=points[...,0]*side+depth*tan*aspect
 return np.minimum(np.minimum(below,away),depth-1.2)
def ranges(mask):
 pos=np.where(mask)[0]
 if not len(pos): return []
 return [(int(a[0]),int(a[-1])) for a in np.split(pos,np.flatnonzero(np.diff(pos)>1)+1)]
@lru_cache(None)
def modeldata(who):
 _,f,ma,world=match.mesh(who)
 with gzip.open(match.work/(who+'.json.gz'),'rt',encoding='utf8') as fd:data=json.load(fd)
 P=np.array(data['points']);F=np.array(data['faces'])
 n=len(report.raw['points'])
 _,unique,vmap=np.unique(P.round(4),axis=0,return_index=True,return_inverse=True)
 keep=~np.isin(ma,[1,19])
 mesh=np.vstack((f[keep],n+unique[vmap[F]])); materials=np.r_[ma[keep],np.ones(len(F),int)]
 colors=np.array([[83,89,92],[234,194,164],[230,189,155],[70,74,82],[52,55,63],[106,68,42],[98,64,39],[49,49,55],[75,78,79],[52,68,52],[46,50,51],[116,78,48],[52,68,52],[173,126,75],[187,108,69],[173,126,75],[75,78,79],[187,108,69],[83,89,92],[35,52,134]],float)
 return world,mesh,materials,colors
def render(pg,source_frame,camera,who='Jason'):
 skinpose,f,m,colors=modeldata(who)
 visible=np.ones(20,bool)
 visible[[0,8,13,14,9]]=source_frame<222.
 visible[[12,15,16,17,18]]=source_frame>=270.
 return match.raster(skinpose(pg),f,m,colors,visible,*camera)

def inspect(g,role='reload',tag='Jason',step=2):
 p,f,pose=body(tag);lr,rr=rims(tag);out=[]
 left=f[np.all(p[f,0]<0,axis=1)]
 vis=visibility(role)
 for i in range(0,len(g),step):
  v=pose(g[i])
  box=report.past if vis[i,0] else report.future if vis[i,2] else None
  gap=clearance(box(g[i]),left,v) if box else .95
  out.append([i,distance(v[lr],1).max(),distance(v[rr],-1).max(),gap])
 z=np.array(out)
 for j in [1,2,3]:
  A=z[:,j]*(-1 if j==3 else 1)
  print(j,'peak',A.max().round(2),'frame',int(z[A.argmax(),0]),'intervals',[(a*step,b*step) for a,b in ranges(A>0)][:12],flush=True)
 for side in 'lr':
  ii=chain(side)
  for j in [ii[1],ii[4],ii[6],ii[7]]:
   r=g[:,j,:3,:3]/100
   a0=np.rad2deg(R.from_matrix(r[1:]@T(r[:-1])).magnitude())
   print(names[j],a0.max().round(1),int(a0.argmax()),ranges(a0>18)[:8])
 return z
if __name__=='__main__':
 role=keys[int('empty' in sys.argv)]
 g=np.load(job/(role+'.npy'))
 if 'check' in sys.argv:inspect(g,role)
 else:
  ids=[int(i) for i in sys.argv[1:] if i.isdigit()] or [0,54,110,124,136,148,160,174,185,198,210,220,255,270,295,310,325,343,355,365,379,396,406,415,435,471,490]
  def pic(i):
   p=Image.fromarray(render(g[i],i,(880,496,367,440,248))).resize((405,228),Image.Resampling.LANCZOS)
   ImageDraw.Draw(p).text((8,8),str(i),fill='white')
   return np.array(p)
  Image.fromarray(np.vstack([np.hstack([pic(j) for j in ids[n:n+3]]) for n in range(0,len(ids),3)])).save(job/'sketch.png')
