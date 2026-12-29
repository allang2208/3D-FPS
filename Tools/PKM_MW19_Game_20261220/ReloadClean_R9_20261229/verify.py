"""Contact and continuity evidence for both candidate takes, independent of UE."""
from surface import *
ledger={}
def held(Q,grab,hand,scale):
 z=Q[192:203]
 delta=np.linalg.inv(z[:,grab])@z[:,hand]
 r=delta[:,:3,:3]
 return dict(travel_mm=round(float(magnitude(delta[:,:3,3]-delta[0,:3,3]).max()*scale*10),4),
             max_deg=round(float(R.from_matrix(r@r[0].T).magnitude().max()*180/np.pi),4))
for role,tag in zip(keys,['Jason','Kaitlin']):
 g=np.load(job/(role+'.npy'))
 src=source(role)
 i,j=rims(tag);np.savez(job/(tag+'_rim.npz'),L=i,R=j)
 print(role,flush=True)
 result=inspect(g,role,tag,1)
 a0=visibility(role)
 use=a0[:,0]|a0[:,2]
 rigid={}
 for side in 'lr':
  seg=chain(side)
  for j in (seg[4],seg[-1]):
   err=magnitude(g[:,j,:3,3]-g[:,parents[j],:3,3])-magnitude(bind[j,:3,3]-bind[parents[j],:3,3])
   rigid[names[j]]=round(float(np.max(abs(err))*10),7)
 angles=held(g,root,h,100.)
 contact=dict(samples=int(use.sum()),min_clearance_lower_bound_mm=round(float(result[use,3].min()*10.),4),overlap_candidates=np.flatnonzero(use&(result[:,3]<=0)).tolist())
 entry=dict(source_record=49 if role=='reload' else 48,length_s=9.70,frames=len(g),left_hand_and_arm_box=contact,arm_length_change_mm=rigid,held_3200_3367_ms=angles,reference_held=held(src,joint('tag_sling'),joint('j_wrist_le'),2.54))
 print(entry,flush=True)
 ledger[role]=entry
(job/'body_report.json').write_text(json.dumps(ledger,indent=2))
