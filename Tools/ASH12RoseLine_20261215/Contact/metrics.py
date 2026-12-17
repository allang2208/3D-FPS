"""Inspect continuity in the real sampled actor-local poses without folding camera motion into wrist articulation."""
from prepare import *
data=cur
file=json.load(open(H/'Gallery/new.json'))
new=np.stack([pose(v) for v in file['frames'].values()])
def axes(p):
    q=p[:,:,:3,:3];v=p[:,:,:3,3]
    frame=q[:,2].transpose(0,2,1)@q[:,3]
    b=v[:,3]-v[:,2]
    def diff1(a):return np.r_[0, np.linalg.norm(np.diff(a,axis=0),axis=1)]
    def rstep(a):return np.r_[0,R.from_matrix(a[1:]@a[:-1].transpose(0,2,1)).magnitude()*180/np.pi]
    return {'wrist_bend':np.rad2deg(np.arccos(np.clip(-(b*q[:,3,:,0]).sum(1)/np.linalg.norm(b,axis=1),-1,1))),
          'wrist_turn':rstep(frame),'palm_turn':rstep(q[:,3]),'elbow_step':diff1(v[:,2]),'wrist_step':diff1(v[:,3]),'wrist_acceleration':diff1(np.diff(v[:,3],axis=0,prepend=v[:1,3])),
          'forearm_step':rstep(q[:,2]),'palm_shift':diff1(v[:,13]),'finger_rotation':np.max([rstep(q[:,parent[k]].transpose(0,2,1)@q[:,k]) for k in range(10,25)],axis=0)}
def peaks(a,i,j):
    return {k:[round(float(x[2*i:2*j+1].max()),4),round(i+x[2*i:2*j+1].argmax()/2,1)] for k,x in a.items()}
diff={}
for label,p in [('old',data),('new',new)]:
 a=axes(p)
 print(label,'all',peaks(a,0,198),'return',peaks(a,174,198),'release',peaks(a,0,32))
 diff[label]=dict(full=peaks(a,0,198),end=peaks(a,174,198),start=peaks(a,0,32),series={k:np.round(x,5).tolist() for k,x in a.items()})
def lengths(p):
 return np.linalg.norm(p[:,[3,2,*range(10,25)],:3,3]-p[:,[2,1,*parent[10:25]],:3,3],axis=-1)
diff['max_length_error']=float(np.abs(lengths(data)-lengths(new)).max())
diff['idle_transition']=float(np.linalg.norm(pose(file['idle']['0'])[3,:3,3]-new[-1,3,:3,3]))
diff['prop_delta']=float(np.max(np.abs(new[:,[4,5,26]]-data[:,[4,5,26]])))
diff['handedness']=int(len(new))
for k in ('max_length_error','idle_transition','prop_delta'):print(k,diff[k])
(V/'Records/continuity.json').write_text(json.dumps(diff))
