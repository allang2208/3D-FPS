"""Inspect R1. Carry only the returning support arm on the native lookat01 clock."""
from native_take import *
import hashlib
left=chain('l')[:-1]+list(range(h,a))
def bind_change(G,j):return rotations(G,j)@rotations(bind,j).T
def point(x,j):return x[...,j,:3,3]
def set_pose(out,j,rot,p):
 out[:,j,:3,:3]=rot@bind[j,:3,:3];out[:,j,:3,3]=p
def solve():
 original=read('inspect')
 old=pose(original)
 idle=pose(read('idle')[:1])[0]
 src,points,rel,B,O=relative_clip()
 # Preserve both the box inspection and its authored finger contacts until the transition into the release.
 approach=weight(237,256)
 plant=weight(253,268)
 finish=weight(322,340)
 reseat=weight(296,322)
 wrist=joint('j_wrist_le')
 rest_x=point(bind,palm)-point(bind,h)
 rest_y=point(bind,idx('index_01_l'))-point(bind,idx('ring_01_l'))
 axes=basis(rest_x,rest_y)
 baseaxes=basis(points[0,joint('j_mid_le_1')]-points[0,wrist],
                points[0,joint('j_index_le_1')]-points[0,joint('j_ring_le_1')])
 palm_world=P@src[:,wrist,:3,:3]@src[0,wrist,:3,:3].T@P.T@baseaxes@axes.T
 palm_rel=T(B)@palm_world
 # Absolute palm seating against the current idle in receiver space.
 # Reuse only the approved neutral handguard calibration on the same skeleton.
 # No reload time curve or elbow path is mixed into the inspection.
 neutral=np.load(art/'ReloadClean_R9_20261229/reload_local.npz')['keys'][0].astype(float)
 held=pose(neutral[None])[0]
 grip=local(idle,palm)-(local(held,palm)-local(held,h))
 seat=rotations(held,root).T@bind_change(held,h)
 f=rel[:,wrist].copy()
 f+=plant[:,None]*(grip-rel[0,wrist])
 f+=arc(239,246,253,264)[:,None]*[1.68,1.86,.42]
 f=mix(f,grip,plant)
 f=mix(f,local(idle,h),reseat)
 H=O+carry(B,f)
 H=mix(point(old,h),H,approach)
 H+=carry(B,arc(231,240,245,251)[:,None]*[0.,.4,.12])
 palm_rel=slerp(palm_rel,seat,plant)
 palm_rel=slerp(palm_rel,rotations(idle,root).T@bind_change(idle,h),reseat)
 hand=slerp(bind_change(old,h),B@palm_rel,approach)
 # Same clock for shoulder, elbow pole, wrist, palm and fingers. Rotate the
 # arm in the carrier frame for the last part of the lift.
 shoulder,elbow,wr=[points[:,joint(n)] for n in ('j_shoulder_le','j_elbow_le','j_wrist_le')]
 U0=point(bind,e)-point(bind,u)
 F0=point(bind,h)-point(bind,e)
 L1,L2=magnitude(U0),magnitude(F0)
 fore=unit(wr-elbow)
 fwd=carry(T(B),-fore*L2)
 # Move outside the front corner as the wrist comes off the box. Keep the
 # y coordinate of the elbow continuous after the stock-hold safeguard.
 side=weight(246,261)
 fwd[:,1]=fwd[:,1]+.5*side*np.logaddexp(0.,2.*(-3.55-fwd[:,1]))
 fwd[:,::2]=unit(fwd[:,::2])*np.sqrt(np.maximum(.1,L2*L2-fwd[:,1]**2))[:,None]
 # Follow the underside of the handguard during the last receiver roll.
 # The box corner must be passed first; bringing the elbow forward too early
 # forces a side-on palm during the lift.
 fwd[:,2]-=arc(254,280,298,316)*6.2
 fwd=smooth(fwd,3.2,axis=0)
 fore=-carry(B,unit(fwd))
 fore=unit(mix(unit(point(old,h)-point(old,e)),fore,approach))
 fore=unit(mix(fore,unit(smooth(fore,2.55,axis=0)),arc(239,245,265,272)))
 E=H-L2*fore
 target=shoulder.copy()
 target[:,2]-=8.*weight(248,265)
 upper=unit(mix(unit(elbow-shoulder),unit(E-target),.65*weight(245,260)))
 upper=unit(mix(unit(point(old,e)-point(old,u)),upper,approach))
 A=E-L1*upper
 # Orient each new bone from the rest flexion plane. Extract a single
 # unwrapped twist over the complete return, then distribute it rigidly.
 hinge=basis(fore,upper)@basis(F0,U0).T
 top=between(carry(hinge,U0),upper)@hinge
 proj=between(carry(hand,unit(F0)),fore)@hand
 q=R.from_matrix(proj@T(hinge)).as_rotvec()
 axial=np.rad2deg(np.unwrap((q*fore).sum(1)))
 axial-=360.*round(axial[-1]/360.)
 axial=smooth(axial,1.8,mode='nearest')
 out=old.copy()
 for j,part,factor in [(u,0.,.08),(a,1/3,.09),(b,2/3,.12),(e,0.,.20),(d,1/3,.48),(k,2/3,.79)]:
  high=j in (u,a,b)
  ray,rot,x,y=(upper,top,A,E) if high else (fore,hinge,E,H)
  target_rot=Q(ray,axial*factor)@rot
  direction=point(old,e)-point(old,u) if high else point(old,h)-point(old,e)
  carried=between(direction,ray)@bind_change(old,j)
  set_pose(out,j,slerp(carried,target_rot,approach),x+part*(y-x))
 collar=point(old,u)-point(old,c)
 new=unit(mix(unit(collar),unit(shoulder-points[:,joint('j_clavicle_le')]),approach))
 set_pose(out,c,between(collar,new)@bind_change(old,c),A-new*magnitude(point(bind,u)-point(bind,c)))
 set_pose(out,h,hand,H)
 for digit in ('index','middle','ring','pinky','thumb'):
  key='mid' if digit=='middle' else digit
  parent=h
  prev=hand
  if digit!='thumb':
   j=idx(digit+'_metacarpal_l')
   set_pose(out,j,hand,point(out,h)+carry(hand,point(bind,j)-point(bind,h)))
   parent=j
  for n in (1,2,3):
   j=idx(digit+f'_0{n}_l')
   src_id=joint(f'j_{key}_le_{n}')
   child=f'j_{key}_le_{n+1}'
   to=points[:,joint(child)]-points[:,src_id] if child in info['names'] else src[:,src_id,:3,0]@P.T
   base_dir=point(bind,j+1)-point(bind,j) if n<3 else bind[j,:3,0]
   orient=between(carry(prev,unit(base_dir)),unit(to))@prev
   set_pose(out,j,orient,point(out,parent)+carry(prev,point(bind,j)-point(bind,parent)))
   prev=orient;parent=j
 # Keep the original mesh's local joint offsets, with a tangential handoff
 # to the exact idle on the held receiver. Freeze finger curls once seated.
 solved=to_local(out)
 v=original.copy();idle0=read('idle')[0]
 for j in left:
  end=finish
  if j>h and j<a:
   solved[:,j,3:7]=R.from_matrix(slerp(R.from_quat(original[:,j,3:7]).as_matrix(),
                       R.from_quat(solved[:,j,3:7]).as_matrix(),approach)).as_quat()
   solved[:,j,:3]=original[:,j,:3]
   solved[:,j,3:7]=R.from_matrix(slerp(R.from_quat(solved[:,j,3:7]).as_matrix(),R.from_quat(neutral[j,3:7]).as_matrix(),plant)).as_quat()
   end=reseat
  r=slerp(R.from_quat(solved[:,j,3:7]).as_matrix(),R.from_quat(idle0[j,3:7]).as_matrix(),end)
  v[:,j,3:7]=R.from_matrix(r).as_quat()
  v[:,j,:3]=mix(solved[:,j,:3],idle0[j,:3],end)
  if j in (e,h):
   length=L1 if j==e else L2
   v[:,j,:3]=unit(v[:,j,:3])*length/100.
  v[:232,j]=original[:232,j]
  v[340:,j]=idle0[j]
  q=v[:,j,3:7]
  q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(1)<0,-1.,1.))[:,None]
 # Preserve the planted palm in gun space through the local idle cross-fade.
 # Translate the clavicle only, with no extra twist or forearm scaling.
 test=pose(v)
 pivot=O+carry(B,local(idle,palm))
 fix=carry(np.linalg.inv(test[:,parents[c],:3,:3]),pivot-point(test,palm))
 v[264:340,c,:3]+=fix[264:340]*arc(264,268,336,340)[264:340,None]
 return v
if __name__=='__main__':
 v=solve()
 v.astype('<f4').tofile(work/'return.bin')
 g=pose(v)
 digest=hashlib.sha256((work/'return.bin').read_bytes()).hexdigest()
 (work/'channels.json').write_text(json.dumps(dict(sha256=digest,bones=names,tracks=[names[i] for i in left],frames=len(g),source='lookat01',take=55),indent=2))
 print('PKM inspection:',len(left),'tracks',len(g),'samples')
