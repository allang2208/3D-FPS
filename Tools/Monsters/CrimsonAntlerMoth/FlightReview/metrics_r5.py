"""Measure the four shipped R5 sequences in centimetres and sample the R4 comparison under the same rig."""
from motion import *
import hashlib
assert r5
prev=json.loads((batch.parent/'Before/ue-r4.json').read_bytes())
saved=json.loads((batch.parent/'installed.json').read_bytes())
quarters=json.loads((work/'ue-quarter.json').read_bytes())
def joints(a,tag):
    return np.array([pos(a,x) for x in tag])
def mag(v):
    return np.linalg.norm(v,axis=-1)
def offset(a):
    return np.round(np.ptp(a,axis=0),3).tolist()
def drift(pts,start,end):
    return float(mag(pts[start,:2]-pts[end,:2]))
def trajectory(a,k):
    chest=pos(a,'thorax')
    wl=pos(a,'wing_l_04');wr=pos(a,'wing_r_04')
    ang=Rotation.from_matrix(a[:,1,:3,:3])
    r={'chest_xyz_span':offset(chest),'l_wing_xyz_span':offset(wl),'r_wing_xyz_span':offset(wr),
       'max_wing_step':float(max(mag(np.diff(wl,axis=0)).max(),mag(np.diff(wr,axis=0)).max())),
       'chest_peak_step':float(mag(np.diff(chest,axis=0)).max())}
    if k=='Death':
        r.update(last_4_approach_body_drop_cm=float(chest[32,2]-chest[36,2]),
                 opposite_wing_Z_drop_cm=float(wr[32,2]-wr[36,2]),
                 loaded_wing_Z_drop_cm=float(wl[32,2]-wl[36,2]),
                 approach_rotation_deg=float(np.degrees((ang[36]*ang[32].inv()).magnitude())),
                 pivot_xy_drift_cm=drift(wl,32,36),
                 settled_drift_cm=drift(chest,90,120))
    if k=='Knockdown':
        r.update(landing_angle_deg=float(np.degrees((ang[35]*ang[26].inv()).magnitude())),
                 pivot_xy_drift_cm=drift(wr,25,29))
    return r
report={'fps':60,'units':'cm','source':'UE compressed poses, no world displacement','items':{}}
groups=geom['groups']
def group(mask):
    return np.flatnonzero(np.isin(groups,[j for j,b in enumerate(bones) if mask(b)]))
cg=group(lambda n:n=='thorax' or n=='head' or n.startswith('abdomen'))
lg=group(lambda n:n.startswith('wing_l'))
rg=group(lambda n:n.startswith('wing_r'))
tips=group(lambda n:n.endswith('_04'))
faces=geom['inds'][geom['faces']]
edges=np.unique(np.sort(np.vstack([faces[:,[0,1]],faces[:,[0,2]],faces[:,[1,2]]]),axis=1),axis=0)
ds=mag(geom['xyz'][edges[:,0]]-geom['xyz'][edges[:,1]])
edges=edges[ds>.00001];ds=ds[ds>.00001]
report.update(vertices=len(groups),nonzero_edges=len(edges))
for key in ('Knockdown','DownedLoop','KnockdownRecover','Death'):
    assert data['sha256'][key]==saved['AS_CrimsonAntlerMoth_'+key]['sha256']
    a=ue[key]
    assert len(a)=={'Knockdown':73,'DownedLoop':97,'KnockdownRecover':85,'Death':121}[key]
    result=report['items'][key]={'R4':trajectory(old[key],key),'R5':trajectory(a,key)}
    result['max_chest_import_delta_cm']=float(mag(pos(a,'thorax')-pos(author[key],'thorax')).max())
    clearance=[];maxstretch=[];contact_steps=[]
    last=None
    for i,m in enumerate(a):
        x=skin(m)
        clearance.append([float(np.min(x[:,2])+58.3)]+[float(np.min(x[part,2])+58.3) for part in (cg,lg,rg)])
        stretch=mag(x[edges[:,0]]-x[edges[:,1]])/ds
        maxstretch.append([float(stretch.max()),int(np.sum(stretch>2))])
        if last is not None:
            vel=x-last;common=vel.mean(0);residual=np.sqrt(np.mean(np.sum((vel-common)**2,axis=-1)))
            contact_steps.append([float(mag(common)),float(residual),float(mag(vel).max())])
        last=x
    stamps=np.array(clearance)
    # Include the sub-frame UE interpolation of all joints, not only integer keys.
    sub=np.array(quarters[key])
    assert len(sub)==(len(a)-1)*4+1
    cols=sub[:,:,3:7]
    qa=Rotation.from_quat(cols[:-1:4].reshape(-1,4))
    qb=Rotation.from_quat(cols[4::4].reshape(-1,4))
    for j in (1,2,3):
        q=Rotation.from_quat(cols[j::4].reshape(-1,4))
        interp=qa*Rotation.from_rotvec((qa.inv()*qb).as_rotvec()*j*.25)
        result['quarter_'+str(j)+'_max_deg']=float(np.degrees((interp.inv()*q).magnitude()).max())
    result.update(contact=[dict(frame=i,min=round(float(v[0]),3),core=round(float(v[1]),3),
        left=round(float(v[2]),3),right=round(float(v[3]),3)) for i,v in enumerate(clearance)],
        max_stretch=max(x[0] for x in maxstretch),edge_frames_gt_2=sum(x[1] for x in maxstretch),
        min_floor_gap_cm=float(stamps[:,0].min()),max_hold_gap_cm=float(stamps[:,0].max()) if key=='DownedLoop' else None,
        step_mean_residual_peak_cm=np.round(contact_steps,3).tolist())
    print(key,'clearance',round(result['min_floor_gap_cm'],4),'peak stretch',round(result['max_stretch'],3),
          'edges>2',result['edge_frames_gt_2'],'interp deg',round(max(v for k,v in result.items() if k.endswith('_max_deg')),4),
          'import cm',round(result['max_chest_import_delta_cm'],4),flush=True)
report['seams_cm']={}
for a,b in [('Knockdown','DownedLoop'),('DownedLoop','DownedLoop'),('DownedLoop','KnockdownRecover'),('KnockdownRecover','Knockdown')]:
    report['seams_cm'][a+' -> '+b]=float(mag(skin(ue[a][-1])-skin(ue[b][0])).max())
print('seams',report['seams_cm'],flush=True)
for name in ('fall','finish'):
    arr,tags=edit(ue,name)
    cut=[210] if name=='fall' else [152]
    for i in cut:
        pts=[skin(arr[j]) for j in range(i-1,i+13)]
        report[name+'_entry_floor_cm']=[round(float(x[:,2].min()+58.3),3) for x in pts]
print('ground kill minimum height',report['finish_entry_floor_cm'],flush=True)
(batch/'motion.json').write_text(json.dumps(report,indent=2))
