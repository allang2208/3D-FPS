"""Fit only the rear interface, keeping installation height and outside cargo detail."""
import json,os,hashlib,sys
from pathlib import Path
import numpy as np
from scipy.ndimage import distance_transform_edt,gaussian_filter,map_coordinates
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
from preserve_sections import repair
from fit_geometry import contact_field

P=Path('D:/FPS3D/FPSGAME');R=Path(os.environ['BACKPACK_FIT_RUN_DIR'])
read=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
plan=read(R/'plan.json');records=read(R/'captured.json');frames=read(R/'Surfaces/frames.json')
out=R/'Authored';out.mkdir(exist_ok=True);dest='/Game/Characters/BackpackFit20261024/'+R.name

def norm(rig,v):
    d=frames[rig];return (v-np.asarray(d['translation']))@np.asarray(d['matrix']).T
def native(rig,v):
    d=frames[rig];return v@np.asarray(d['matrix'])+d['translation']
def load(path):
    return np.fromfile(Path(records[path]['folder'])/'positions.bin',dtype='<f4').reshape(-1,3).astype(float)
def sampler(xs,zs,values,sigma=0):
    valid=np.isfinite(values)
    if not valid.any():raise RuntimeError('Empty surface field')
    nearest=distance_transform_edt(~valid,return_distances=False,return_indices=True)
    grid=values[tuple(nearest)]
    if sigma:grid=gaussian_filter(grid,sigma)
    def sample(points):
        return map_coordinates(grid,np.vstack([(points[:,0]-xs[0])/(xs[1]-xs[0]),(points[:,2]-zs[0])/(zs[1]-zs[0])]),order=1,mode='nearest')
    return sample

def smooth01(x):
    x=np.clip(x,0.,1.);return x*x*(3.-2.*x)

def contact_warp(shell,surface):
    shift_z=float(surface['shoulder_shift']) if 'shoulder_shift' in surface else 0.
    back=sampler(shell['xs'],shell['zs'],shell['rear'],.6)
    front=sampler(shell['xs'],shell['zs'],shell['front'],.6)
    body=sampler(surface['xs'],surface['zs'],surface['guarded_rear'],1.3)
    samples=shell['rear_points']
    # Solve natural SO(3) anatomical seating pitch around the upper shoulder-strap anchor
    # so both upper-scapular and lower-lumbar pads rest flush without stretching side pouches!
    up=samples[(np.abs(samples[:,0])>=2.2)&(np.abs(samples[:,0])<=9.8)&(samples[:,2]>=126.+shift_z)&(samples[:,2]<=139.+shift_z)]
    lo=samples[(np.abs(samples[:,0])>=2.2)&(np.abs(samples[:,0])<=9.8)&(samples[:,2]>=102.+shift_z)&(samples[:,2]<=116.+shift_z)]
    if len(up)>=12 and len(lo)>=12:
        up_gap=float(np.quantile(body(up)-up[:,1],.25))
        lo_gap=float(np.quantile(body(lo)-lo[:,1],.25))
        dz=max(15.,float(np.median(up[:,2])-np.median(lo[:,2])))
        pitch_deg=float(np.clip(np.degrees(np.arctan2(lo_gap-up_gap,dz)),-1.5,5.8))
    else:
        pitch_deg=0.
    rad=np.radians(pitch_deg);c,s=float(np.cos(rad)),float(np.sin(rad))
    piv=np.array([0.,-11.5,135.+shift_z])
    def rot_yz(pts):
        qy=pts[:,1]-piv[1];qz=pts[:,2]-piv[2]
        res=pts.copy()
        res[:,1]=piv[1]+qy*c-qz*s
        res[:,2]=piv[2]+qy*s+qz*c
        return res
    rp_r=rot_yz(samples)
    pads=rp_r[(np.abs(rp_r[:,0])>=2.2)&(np.abs(rp_r[:,0])<=9.8)&(rp_r[:,2]>105.+shift_z)&(rp_r[:,2]<140.+shift_z)]
    if len(pads)<16:
        pads=rp_r[(np.abs(rp_r[:,0])<10.)&(rp_r[:,2]>104.+shift_z)&(rp_r[:,2]<141.+shift_z)]
    shift=float(np.clip(np.quantile(body(pads)-pads[:,1],.28)-.22,-10.,18.))
    correction=np.zeros_like(shell['rear'])
    def correction_at(q):
        return map_coordinates(correction,np.vstack([(q[:,0]-shell['xs'][0])/.5,(q[:,2]-shell['zs'][0])/.5]),order=1,mode='nearest')
    def warp(q):
        qr=rot_yz(q)
        b0,f0=back(q),front(q);depth=np.maximum(b0-f0,.2)
        b_ry=piv[1]+(b0-piv[1])*c-(q[:,2]-piv[2])*s
        b_rz=piv[2]+(b0-piv[1])*s+(q[:,2]-piv[2])*c
        bq=np.column_stack([q[:,0],np.zeros(len(q)),b_rz])
        margin=.18+.34*np.exp(-(q[:,0]/2.8)**2)
        raw_wanted=body(bq)-margin-(b_ry+shift)-correction_at(q)
        # Strict central pad window so side canteen/utility pouches (|x| >= 11.8) have 0.000 local warp!
        wx_pull=1.-smooth01((np.abs(q[:,0])-8.8)/3.)
        wz_pull=smooth01((b_rz-(100.+shift_z))/4.5)*(1.-smooth01((b_rz-(143.5+shift_z))/4.5))
        w_pull=wx_pull*wz_pull
        wx_push=1.-smooth01((np.abs(q[:,0])-10.8)/3.)
        wz_push=smooth01((b_rz-(96.+shift_z))/4.5)*(1.-smooth01((b_rz-(149.+shift_z))/4.5))
        w_push=wx_push*wz_push
        wanted=np.clip(raw_wanted,0.,1.15)*w_pull+np.minimum(raw_wanted,0.)*w_push
        band=np.maximum(depth-.9,.2)
        thin=np.clip((3.6-depth)/1.8,0.,1.)*w_pull
        change=np.clip(wanted,-.45*band,1.15)*(1.-thin)+np.clip(wanted,-2.2,1.15)*thin
        band_eff=np.minimum(band,np.maximum(depth*.45,np.abs(change)*1.85))
        t=np.clip((q[:,1]-(b0-band_eff))/np.maximum(band_eff,.2),0.,1.);blend=t*t*(3.-2.*t)
        blend=blend*(1.-thin)+thin
        delta=qr-q
        delta[:,1]+=shift+change*blend
        return delta
    cargo=shell['positions'];faces=shell['triangles'];v_ids=np.unique(faces)
    body_valid=sampler(surface['xs'],surface['zs'],np.isfinite(surface['guarded_rear']).astype(float))
    for _ in range(4):
        changed=cargo+warp(cargo);t=changed[faces]
        moved=np.vstack([changed[v_ids],t.mean(1),(t[:,0]+t[:,1])*.5,(t[:,1]+t[:,2])*.5,(t[:,2]+t[:,0])*.5])
        valid=(np.abs(moved[:,0])<12.0)&(moved[:,2]>96.+shift_z)&(moved[:,2]<150.+shift_z)&(body_valid(moved)>.9)
        needed=np.where(valid,np.maximum(0.,moved[:,1]-(body(moved)+.26)),0.)
        if needed.max(initial=0.)<.05:break
        per_vertex=np.zeros(len(cargo));np.maximum.at(per_vertex,v_ids,needed[:len(v_ids)])
        per_face=needed[len(v_ids):].reshape(4,-1).max(0)
        for corner in range(3):np.maximum.at(per_vertex,faces[:,corner],per_face)
        grid=np.zeros_like(correction)
        xi=np.clip(np.rint((cargo[:,0]-shell['xs'][0])/.5).astype(int),0,len(shell['xs'])-1)
        zi=np.clip(np.rint((cargo[:,2]-shell['zs'][0])/.5).astype(int),0,len(shell['zs'])-1)
        np.maximum.at(grid,(xi,zi),per_vertex)
        correction+=gaussian_filter(grid,.95)
    changed=cargo+warp(cargo);t=changed[faces]
    moved=np.vstack([changed[v_ids],t.mean(1),(t[:,0]+t[:,1])*.5,(t[:,1]+t[:,2])*.5,(t[:,2]+t[:,0])*.5])
    valid=(np.abs(moved[:,0])<11.5)&(moved[:,2]>97.+shift_z)&(moved[:,2]<148.+shift_z)&(body_valid(moved)>.9)
    over=moved[valid,1]-(body(moved[valid])+.35) if np.any(valid) else np.zeros(1)
    resid=float(np.maximum(0.,np.quantile(over,.992))) if len(over) else 0.
    if resid>.02:shift-=min(resid,1.8)
    return warp,shift,pitch_deg,rot_yz

rows=[];statics=[];dedup={}
only=sys.argv[sys.argv.index('--item')+1] if '--item' in sys.argv else None
if only and (R/'authored.json').exists():
    previous=read(R/'authored.json');rows=[r for r in previous['rows'] if r['item']!=only]
    used={r.get('rigid_mesh') for r in rows};statics=[s for s in previous['statics'] if s['asset']+'.'+s['asset'].rsplit('/',1)[-1] in used]

for row in plan['rows']:
    if only and row['item']!=only:continue
    gravity='hanging_pack' in row
    if gravity and not plan.get('include_gravity'):continue
    rig=row['rig'];path=row['mesh'];v=load(path);folder=Path(records[path]['folder'])
    mask=np.fromfile(folder/'mask.bin',dtype='<f4');f=np.fromfile(folder/'triangles.bin',dtype='<i4').reshape(-1,3)
    points=norm(rig,v);key=rig+'_'+row['item']+'_'+(row['shirt'] or 'bare')
    surface=np.load(R/'Surfaces'/(rig+'_'+(row['shirt'] or 'bare')+'.npz'))
    shift_z=float(surface['shoulder_shift']) if 'shoulder_shift' in surface else 0.
    if gravity:
        # Preserve native diagonal sling orientation so both sewn tethers remain taut under gravity
        sling_tilt_native=np.eye(3)
        base_rot=Rotation.from_quat(row['rigid_rotation_quat']).as_matrix()
        new_rot_mat=base_rot
        new_quat=row['rigid_rotation_quat']
        cargo_orig=norm(rig,load(row['rigid_mesh'])@base_rot.T+row['rigid_location'])
        cargo=cargo_orig
        body=sampler(surface['xs'],surface['zs'],surface['guarded_rear'],1.2)
        # Extract foremost (+Y, torso-facing) contact surface per 0.7 cm (x, z) cell on the sling pouch
        in_patch=(cargo[:,0]>=-9.5)&(cargo[:,0]<=12.0)&(cargo[:,2]>=109.+shift_z)&(cargo[:,2]<=137.+shift_z)
        sub=cargo[in_patch]
        keys=np.floor(sub[:,[0,2]]/.7).astype(int)
        order=np.lexsort((-sub[:,1],keys[:,1],keys[:,0]));keys=keys[order]
        front_patch=sub[order[np.r_[True,np.any(keys[1:]!=keys[:-1],axis=1)]]]
        q_gap=float(np.quantile(body(front_patch)-front_patch[:,1],.18))
        shift=float(np.clip(q_gap-.22,-8.,14.))
        delta=np.zeros_like(cargo);delta[:,1]=shift
        cargo_for_tree=cargo_orig;pitch_deg=0.;rot_yz=lambda q:q
    else:
        new_quat=row.get('rigid_rotation_quat')
        sling_tilt_native=np.eye(3)
        shell=np.load(R/'Shells'/(key+'.npz'));warp,shift,pitch_deg,rot_yz=contact_warp(shell,surface);cargo=shell['positions'];delta=warp(cargo)
        cargo_for_tree=cargo
    deform=contact_field(points,mask,surface)
    if row.get('rigid_mesh'):
        tree=cKDTree(cargo_for_tree);_,ids=tree.query(points);end_delta=delta[ids]
    else:end_delta=warp(points)
    blend=mask*mask if gravity else mask
    proposed=points+end_delta*blend[:,None]+deform(points)*(1-blend[:,None])
    result,sections=repair(v,native(rig,proposed),f,mask)
    stem='SK_'+rig+'_'+row['item'].removeprefix('ue_')+'_'+(row['shirt'].removeprefix('ue_') or 'bare')
    file=out/(stem+'.bin');result.astype('<f4').tofile(file)
    data={'rig':rig,'item':row['item'],'shirt':row['shirt'],'source':path,'source_sha256':records[path]['package_sha256'],
          'asset':dest+'/'+rig+'/'+stem,'positions':str(file),'vertices':len(result),'section_reconstruction':sections,
          'pitch_delta_degrees':round(float(pitch_deg),3),'lift_cm':0.,'forward_shift_cm':shift}
    changed_shell=native(rig,cargo_for_tree+delta)
    data.update(bounds_min=np.minimum(changed_shell.min(0),result.min(0)).tolist(),bounds_max=np.maximum(changed_shell.max(0),result.max(0)).tolist())
    translation=native(rig,np.array([0.,shift,0.]))-native(rig,np.zeros(3))
    piv_norm=norm(rig,np.asarray([row['outfit']['backpack_motion']['pivot']]))
    data['motion_pivot']=native(rig,rot_yz(piv_norm)+np.array([[0.,shift,0.]]))[0].tolist()
    cargo_ids=np.arange(len(changed_shell)) if row.get('rigid_mesh') else np.unique(shell['triangles'])
    data['support']={'pivot':data['motion_pivot'],'bounds_min':changed_shell[cargo_ids].min(0).tolist(),'bounds_max':changed_shell[cargo_ids].max(0).tolist()}
    if row.get('rigid_mesh'):
        source=row['rigid_mesh'];rotation=Rotation.from_quat(new_quat).as_matrix()
        location=np.asarray(row['rigid_location'])+translation
        local=(changed_shell-location)@rotation
        raw=local.astype('<f4').tobytes();digest=hashlib.sha256(raw).hexdigest();identity=(source,digest)
        if gravity:dedup[identity]=source
        if identity not in dedup:
            static_stem='SM_'+key.removeprefix('ue_')+'_Contact';static_file=out/(static_stem+'.bin');static_file.write_bytes(raw)
            static={'source':source,'asset':dest+'/'+rig+'/'+static_stem,'positions':str(static_file),'source_sha256':records[source]['package_sha256'],'vertices':len(local)}
            statics.append(static);dedup[identity]=static['asset']+'.'+static_stem
        data.update(rigid_location=location.tolist(),rigid_rotation_quat=new_quat,rigid_mesh=dedup[identity])
    if gravity:
        from fit_sling import update_hanging
        deform_native=lambda q:deform(norm(rig,q))@np.asarray(frames[rig]['matrix'])
        data['hanging_pack']=update_hanging(row['hanging_pack'],translation,deform_native,surface,records[row['body']]['bones'],lambda q:native(rig,q),sling_tilt_native)
    rows.append(data);print('BACKPACK_CONTACT_AUTHORED',key,'forward',round(shift,2),flush=True)

(R/'authored.json').write_text(json.dumps({'revision':R.name,'rows':rows,'statics':statics,'preserved_sling':not any('hanging_pack' in row for row in rows),'method':'Snug rear-interface & 3D shoulder-saddle fit; sleeve-clean surfaces; local seam grazing allowed without large-area clip'},indent=2))
