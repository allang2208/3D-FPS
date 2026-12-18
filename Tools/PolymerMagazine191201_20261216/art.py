from pathlib import Path
import numpy as np,trimesh,pickle,json
from scipy.interpolate import PchipInterpolator
t=Path(__file__).resolve().parent;root=t.parents[1];cache=root/'Work'/t.name;w=cache/'ContourFinal_20261217';w.mkdir(parents=True,exist_ok=True)
old=root/'Tools/QBZ191Obsidian_20261215/V4'
prod=Path('F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215')/'V5_1'
pk,ch,labels,pal,slots=pickle.load((prod/'Inputs/uv.pkl').open('rb'))
o=next(q for q in pk if q['part']=='04_MAG')
pts=o['p'].astype('d');fi=o['f'];tex=o['packed'].copy();tex[:,:,1]=1.-tex[:,:,1]
m=trimesh.Trimesh(pts,fi,process=False)
comp=trimesh.graph.connected_component_labels(m.edges_unique,node_count=len(pts))
fc=comp[fi[:,0]]
order=pts[fi]
def center(k):return pts[comp==k].mean(0)[:2]
stripes=np.array([center(k) for k in (12,16,20,24)])
cx,cy,_=np.linalg.lstsq(np.column_stack((2*stripes,np.ones(len(stripes)))),np.sum(stripes**2,axis=1),rcond=None)[0]
c=np.array([cx,cy])
def theta(a):return np.arctan2(a[...,1]-cy,a[...,0]-cx)
def rad(a):return np.linalg.norm(a[...,:2]-c,axis=-1)
pitch=float(np.median(np.diff(theta(stripes))))
seam=theta(stripes)[2]+pitch*.23
# Arc coordinate of the V5 artist's repeated embossed cross bands.
normal=np.array([-np.sin(seam),np.cos(seam)])
def turn(v,ang):
 d=v[...,:2]-c
 a=np.cos(ang);b=np.sin(ang)
 n=v.copy()
 n[...,0]=cx+a*d[...,0]-b*d[...,1]
 n[...,1]=cy+b*d[...,0]+a*d[...,1]
 return n
def sheet_extended():
 # Split only the clear middle field and the continuous side trims. The
 # artwork above the seam (including all hand-contact vertices) is untouched.
 keep=(fc<123)&(fc!=111)
 sign=(pts[:,:2]-c)@normal
 cut=sign[fi]
 hi=keep&(cut.max(1)<=0)
 lo=keep&(cut.min(1)>0)
 rib=np.isin(fc,[20,21,22,23,70,71,72,73,106,107])
 p=[order[hi],turn(order[lo],pitch),turn(order[rib],pitch)]
 uv=[tex[hi],tex[lo],tex[rib]]
 mats=[o['mat'][hi],o['mat'][lo],o['mat'][rib]]
 add=[];coords=[];extra=[]
 def emit(points,material):
  for k in range(2,len(points)):
   triangle=np.array([points[0],points[k-1],points[k]])
   add.append(triangle[:,:3]);coords.append(triangle[:,3:5]);extra.append(material)
 def split(v,ds):
  # All clip intersections are linear interpolation in the original
  # triangle, including its actual per-corner UV (no cross-island sampling).
  left=[];right=[];inter={}
  for i in (0,1,2):
   j=(i+1)%3
   (left if ds[i]<=0 else right).append(v[i])
   if (ds[i]<=0)!=(ds[j]<=0):
    a=v[i]+(v[j]-v[i])*(ds[i]/(ds[i]-ds[j]))
    left.append(a);right.append(a);inter[ds[i]<=0]=a
  return left,right,inter
 def samples(old_angle,loc):
  # Per-chart sweep coordinates: reconstruct the complete donor cell from
  # its actual longitudinal edges at the previous station in the mesh.
  d=np.array([-np.sin(old_angle),np.cos(old_angle)])
  a=(order[loc,:,:2]-c)@d;verts=order[loc];uvs=tex[loc]
  segs=[]
  for i in range(3):
   j=(i+1)%3
   ok=(a[:,i]<0)!=(a[:,j]<0)
   w=(a[ok,i]/(a[ok,i]-a[ok,j]))[:,None]
   u=uvs[ok,i]+w*(uvs[ok,j]-uvs[ok,i])
   x=verts[ok,i]+w*(verts[ok,j]-verts[ok,i])
   segs.extend(np.column_stack([rad(x),x[:,2],u]))
  return np.array(segs)
 # For each longitudinal chart, map fractions on the two donor sections.
 # Samples stay on that chart and its previous embossed pattern.
 from scipy.spatial.distance import cdist
 for chart_id in np.unique(o['ch'][keep&~(hi|lo)]):
  local=(o['ch']==chart_id)&keep
  sampled=[samples(seam-pitch+pitch*i/8,local) for i in range(9)]
  if min(map(len,sampled))==0:raise ValueError(('Interrupted UV chart',chart_id))
  def at(v,k):
   out=v.copy()
   out[:3]=turn(v[:3],pitch*k/8)
   if k==8:return out
   section=sampled[k];cur=sampled[-1]
   # Use either width or the actual depth depending on this island's orientation.
   axis=int(np.argmax(np.ptp(cur[:,:2],axis=0)))
   spans=np.ptp(cur[:,:2],axis=0)
   x=np.array([rad(v[:3]),v[2]])[axis]
   t=(x-cur[:,axis].min())/max(.000001,spans[axis])
   idx=np.argsort(section[:,axis])
   h=section[:,axis].min()+np.clip(t,0.,1.)*np.ptp(section[:,axis])
   out[3:]=[np.interp(h,section[idx,axis],section[idx,k0]) for k0 in (2,3)]
   return out
  for i in np.flatnonzero(local&~(hi|lo)):
   v=np.column_stack([order[i],tex[i]]);mat=o['mat'][i]
   left,right,inter=split(v,cut[i])
   emit(left,mat)
   for pt in right:pt[:3]=turn(pt[:3],pitch)
   emit(right,mat)
   a,b=inter[True].copy(),inter[False].copy()
   # The two boundary lists share their interpolated endpoints.
   a[:3]=turn(a[:3],-pitch);b[:3]=turn(b[:3],-pitch)
   A=[at(a,k) for k in range(9)]
   B=[at(b,k) for k in range(9)]
   for k in range(8):emit([B[k],A[k],A[k+1],B[k+1]],mat)
 return (np.concatenate(p+[np.array(add)]),np.concatenate(uv+[np.array(coords)]),np.concatenate(mats+[np.array(extra)]))
def inset_face(p,edge):
 d=p.copy()
 # Work in the donor artwork's polar frame. Preserve each island and
 # round over its rim, but leave room between the interior and outer trim.
 a=theta(d);r=rad(d)
 inset=np.where(r<448.,edge,-edge)
 b=(a-seam)/pitch
 a=seam+pitch*(b-np.maximum(0.,b-1.08)*np.interp(r,[399.,495.],[.298,.245]))
 d[...,:2]=c+np.stack([np.cos(a),np.sin(a)],-1)*(r+inset)[...,None]
 return d
# The two original opaque illustration layers occupied the same volume.
# Thin the divider and split the bottom tint into two independent faces.
order[fc==110]=inset_face(order[fc==110],2.24)
order[fc==110, :,2]*=.34
def skin(long):
 if long:ps,uv,indices=sheet_extended()
 else:
  mask=(fc<123)&(fc!=111)
  ps,uv,indices=order[mask],tex[mask],o['mat'][mask]
 tint=inset_face(order[fc==111],2.56)
 a=(theta(tint)-seam)/pitch
 tint=turn(tint,pitch*np.maximum(.0,.20*(1.-(a-.16)/1.40)))
 if long:tint=turn(tint,pitch)
 tint[:,:,2]=8.4+tint[:,:,2]*.355
 far=tint[:,::-1].copy();far[:,:,2]*=-1
 return (np.concatenate([ps,tint,far]),np.concatenate([uv,tex[fc==111],tex[fc==111][:,::-1]]),
         np.int32(np.concatenate([indices,o['mat'][fc==111],o['mat'][fc==111]])==list(pal).index('transparent')))
def relief(capacity,long):
 # V5.1 has ten sculpted pairs. Keep the entire geometry, silhouette, angle
 # and UV0 on both faces. The longer window continues in whole pairs.
 originals=list(range(123,143,2))
 rows=[(first,0.) for first in originals]
 if long:
  delta=theta(center(originals[-1]))-theta(center(originals[-2]))
  rows.extend([(originals[-1],delta),(originals[-1],2.*delta)])
 # The game feeds the current count / 64 to the existing opacity mask.
 # UV1 stores whole-count cutoffs. Round the fill ratio to the closest
 # visible row, retaining one row at nonzero fill even for the last unit.
 n=len(rows)
 thresholds=[1]+[((2*i+1)*capacity+2*n-1)//(2*n) for i in range(1,n)]
 pos=[];uv=[];ids=[]
 for (first,angle),threshold in zip(rows,thresholds):
  sel=(fc==first)|(fc==first+1)
  shape=order[sel]
  pos.append(turn(shape,angle) if angle else shape)
  uv.append(tex[sel])
  ids.append(np.full(len(shape),threshold,dtype='i2'))
 return np.concatenate(pos),np.concatenate(uv),np.concatenate(ids),thresholds
def transform_191(v):
 mat=np.array(json.loads((root/'SourceAssets/QBZ191Attachments20260913/geometry_inputs.json').read_text())['qbz']['mag0'])
 v=np.column_stack((v[:,2]/1502+.000688,(v[:,0]-922)/1502,.060775-(v[:,1]-342.4)/1502))
 inv=np.linalg.inv(mat)
 return v@inv[:3,:3].T+inv[:3,3]
frame=np.load(cache/'201_artist_frame.npz');v201=frame['ref']
def transform_201(v):
 # Warp the visual donor into the 201's existing A40 contact silhouette.
 # Use the 201 display's own bind frame and measured upper contour at all times.
 from scipy.interpolate import PchipInterpolator
 h=np.linspace(v201[:,2].max(),v201[:,2].min(),16)
 z=h[0]-(v[:,1]-384.)*(h[0]-h[-1])/(656.-384.)
 knots=[];slices=[]
 for zz in h[:11]:
  src=pts[(comp==0)&(np.abs(pts[:,1]-(384+(h[0]-zz)*272/(h[0]-h[-1])))<5.)]
  target=v201[np.abs(v201[:,2]-zz)<.0055]
  knots.append(-zz)
  slices.append([src[:,0].min(),src[:,0].max(),target[:,1].min(),target[:,1].max(),target[:,0].mean()])
 # Interpolate horizontal profiles in the central field. The last profile
 # continues by a fixed scale so the V5 art below it can keep its own curvature.
 knots=np.asarray(knots);slices=np.array(slices)
 w_new=(slices[:,3]-slices[:,2])/(slices[:,1]-slices[:,0])
 w_new=np.clip(w_new,.00060,.00089)
 y_offset=(slices[:,3]+slices[:,2])*.5-(slices[:,0]+slices[:,1])*.5*w_new
 vals=np.column_stack([w_new,y_offset])
 p=PchipInterpolator(knots,vals)(np.clip(-z,knots[0],knots[-1]))
 y=v[:,0]*p[:,0]+p[:,1]
 width=(v201[:,0].max()-v201[:,0].min())/45.1
 center=(v201[:,0].max()+v201[:,0].min())*.5
 cap=np.clip((h[0]-z)/.025,0,1)
 top=v201[v201[:,2]>h[0]-.01]
 neck=(top[:,0].max()-top[:,0].min())/43.6
 x=center+v[:,2]*(neck+(width-neck)*cap*cap*(3-2*cap))
 inv=np.linalg.inv(frame['idle'])
 return np.column_stack([x,y,z])@inv[:3,:3].T+inv[:3,3]
def place_pair(q,series):
 # Rigid, uniform similarity per sculpt. No vertex-wise silhouette deformation.
 a=q.reshape(-1,3)
 p=a[:,:2]
 _,_,basis=np.linalg.svd(p-p.mean(0),full_matrices=False)
 axis=basis[0]*np.sign(basis[0,0])
 side=np.array([-axis[1],axis[0]])
 local=p@np.column_stack((axis,side))
 mid=(local.max(0)+local.min(0))*.5
 pivot=axis*mid[0]+side*mid[1]
 # The radii carrying the two bevels have a little more space on the tip side.
 pivot+=axis*(448.6-rad(pivot))
 if series=='191':
  xy=(local-mid)@np.stack((axis,side))*.933+pivot
  v=np.column_stack([xy,a[:,2]*.933])
  return transform_191(v).reshape(q.shape)
 # 201 uses its own display frame. Sample the contour only at anchors; the
 # original V5 surface is then placed in a single orthonormal basis.
 H=frame['idle']
 marks=np.array([pivot,pivot+axis*36,pivot-axis*36])
 raw=transform_201(np.column_stack([marks,np.zeros(3)]))@H[:3,:3].T+H[:3,3]
 lean=raw[1,1:]-raw[2,1:]
 lean/=np.linalg.norm(lean)
 normal2=np.array([lean[1],-lean[0]])
 scale=.897/1502.
 xy=raw[0,1:]+((local-mid)@np.stack((lean,normal2)))*scale
 depth=raw[0,0]+a[:,2]*scale
 placed=np.column_stack((depth,xy))
 inv=np.linalg.inv(H)
 return (placed@inv[:3,:3].T+inv[:3,3]).reshape(q.shape)

def assemble(series,xf,ps,gold,indices,cutoffs):
 # Keep UV seams as face-corner data; weld only positions inside each layer.
 parts=[];faces=[];offset=0
 for layer in [xf(np.round(ps.reshape(-1,3),5))]+[place_pair(gold[indices==k],series).reshape(-1,3) for k in cutoffs]:
  xyz,idx=np.unique(layer.astype('f'),axis=0,return_inverse=True)
  parts.append(xyz);faces.append(idx.reshape(-1,3)[:,::-1]+offset)
  offset+=len(xyz)
 return np.concatenate(parts),np.concatenate(faces)

if __name__=='__main__':
 for long in (False,True):
  ps,uv,mats=skin(long)
  for family,capacity,xf in [('191',30,transform_191),('201',40,transform_201)]:
   count=capacity+(10 if long else 0)
   gold,detail,indices,cutoffs=relief(count,long)
   verts,faces=assemble(family,xf,ps,gold,indices,cutoffs)
   coords=np.concatenate([uv,detail])[:,::-1,:]
   surface=np.concatenate([mats,np.full(len(indices),2,dtype='i')])
   levels=np.r_[np.zeros(len(ps)),indices]/64.
   key='SM_Polymer_'+family+('_Long' if long else '_Standard')
   np.savez_compressed(w/(key+'.npz'),p=np.float32(verts),f=np.int32(faces),uv=np.float32(coords),m=np.int32(surface),level=np.float32(levels),capacity=np.int32(count),thresholds=np.int32(cutoffs))
   print(key,len(faces),count,cutoffs,flush=True)
