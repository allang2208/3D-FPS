"""Build clean torso + shoulder-saddle contact fields, excluding hanging arm sleeves."""
import json,os
from pathlib import Path
import numpy as np
from mathutils import Quaternion,Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

P=Path('D:/FPS3D/FPSGAME');R=Path(os.environ.get('BACKPACK_FIT_RUN_DIR',P/'SourceAssets/BackpackFit20261024/ContactFitR3'))
read=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
plan=read(R/'plan.json');records=read(R/'captured.json');out=R/'Surfaces';out.mkdir(exist_ok=True)
rot=lambda q:np.asarray(Quaternion((q[3],q[0],q[1],q[2])).to_matrix())
male={b['name']:b for b in records[plan['rigs']['Jason']['body']]['bones']};frames={};index={}
xs=np.arange(-30.,30.01,.5);zs=np.arange(84.,168.01,.5)
angles=np.arange(128)*2*np.pi/128;polar_z=np.arange(88.,154.01,.5)
sh_xs=np.arange(-18.,18.01,.5);sh_ys=np.arange(-16.,12.01,.5)

def build_kd(pts):
    kd=KDTree(len(pts))
    for i,p in enumerate(pts):kd.insert(Vector(p),i)
    kd.balance()
    return kd

def smooth_spikes_2d(grid,percentile_drop=True):
    """Soften isolated pouch/buckle/pleat spikes so local details graze instead of floating."""
    g=grid.copy()
    valid=np.isfinite(g)
    if not valid.any():return g
    if percentile_drop:
        # 3x3 median-like despike on finite neighbors
        padded=np.pad(g,1,mode='edge')
        neigh=np.stack([padded[i:i+g.shape[0],j:j+g.shape[1]] for i in range(3) for j in range(3)],axis=0)
        med=np.nanmedian(neigh,axis=0)
        # Allow local spikes to protrude up to 3.5 mm above neighborhood median
        g=np.where(valid&np.isfinite(med),np.minimum(g,med+.35),g)
    return g

def smooth_rear_spikes(grid):
    """For rear Y (smaller/more negative Y = further back), soften isolated negative spikes."""
    g=grid.copy()
    valid=np.isfinite(g)
    if not valid.any():return g
    padded=np.pad(g,1,mode='edge')
    neigh=np.stack([padded[i:i+g.shape[0],j:j+g.shape[1]] for i in range(3) for j in range(3)],axis=0)
    med=np.nanmedian(neigh,axis=0)
    return np.where(valid&np.isfinite(med),np.maximum(g,med-.35),g)

for rig,inputs in plan['rigs'].items():
    bones={b['name']:b for b in records[inputs['body']]['bones']};target=bones['spine_04'];source=male['spine_04']
    matrix=rot(source['rotation'])@rot(target['rotation']).T;translation=np.asarray(target['position'])-np.asarray(source['position'])@matrix
    norm=lambda v:(v-translation)@matrix.T
    shoulder=norm(np.asarray(bones['clavicle_l']['position']));shoulder_shift=float(shoulder[2]-male['clavicle_l']['position'][2])
    frames[rig]={'matrix':matrix.tolist(),'translation':translation.tolist(),'shoulder_shift':shoulder_shift}

    def load_raw(path):
        folder=Path(records[path]['folder'])
        v=norm(np.fromfile(folder/'positions.bin',dtype='<f4').reshape(-1,3))
        f=np.fromfile(folder/'triangles.bin',dtype='<i4').reshape(-1,3)
        return v,f

    bv,bf=load_raw(inputs['body'])
    # Split body into torso/shoulder vs outer hanging arms so polar & waist rays never hit arms/sleeves
    z_armpit=132.5+shoulder_shift
    is_body_torso=((np.abs(bv[:,0])<16.8)&(bv[:,2]<z_armpit))|((np.abs(bv[:,0])<19.8)&(bv[:,2]>=z_armpit))
    is_body_arm=(np.abs(bv[:,0])>=18.2)&(bv[:,2]<z_armpit+2.5)
    kd_torso=build_kd(bv[is_body_torso])
    kd_arm=build_kd(bv[is_body_arm]) if np.any(is_body_arm) else None

    def torso_bvh(path,is_garment=False):
        v,f=load_raw(path)
        if not is_garment:
            keep=((np.abs(v[:,0])<17.2)&(v[:,2]<z_armpit))|((np.abs(v[:,0])<20.2)&(v[:,2]>=z_armpit))
            tf=f[np.all(keep[f],axis=1)]
        else:
            # Strip hanging arm-sleeve triangles: closer to outer arm than torso, or wide below armpit
            tri_c=v[f].mean(1)
            wide_low=(np.abs(tri_c[:,0])>17.8)&(tri_c[:,2]<z_armpit)
            wide_hi=(np.abs(tri_c[:,0])>21.0)&(tri_c[:,2]>=z_armpit)
            arm_closer=np.zeros(len(f),dtype=bool)
            if kd_arm is not None:
                for ti,c in enumerate(tri_c):
                    if wide_low[ti] or wide_hi[ti]:
                        arm_closer[ti]=True
                        continue
                    if abs(c[0])>13.5 and c[2]<z_armpit+3.0:
                        dt=kd_torso.find(Vector(c))[2]
                        da=kd_arm.find(Vector(c))[2]
                        if da<dt-.35:arm_closer[ti]=True
            tf=f[~(wide_low|wide_hi|arm_closer)]
        if len(tf)==0:return None
        return BVHTree.FromPolygons(v.tolist(),tf.tolist(),all_triangles=True)

    body_full=BVHTree.FromPolygons(bv.tolist(),bf.tolist(),all_triangles=True)
    body_torso=torso_bvh(inputs['body'],False)
    head=None
    if inputs.get('head'):
        hv,hf=load_raw(inputs['head'])
        hf=hf[np.all(hv[hf,2]<157.+shoulder_shift,axis=1)]
        if len(hf):head=BVHTree.FromPolygons(hv.tolist(),hf.tolist(),all_triangles=True)

    body_rear=np.full((len(xs),len(zs)),np.nan)
    for i,x in enumerate(xs):
        for j,z in enumerate(zs):
            origin=Vector((x,-100,z));direction=Vector((0,1,0))
            hit=body_torso.ray_cast(origin,direction,200)[0] if body_torso else None
            if hit is not None:body_rear[i,j]=hit.y
            if head:
                hit=head.ray_cast(origin,direction,200)[0]
                if hit is not None:body_rear[i,j]=np.fmin(body_rear[i,j],hit.y)

    body_sh_top=np.full((len(sh_xs),len(sh_ys)),np.nan)
    for i,x in enumerate(sh_xs):
        for j,y in enumerate(sh_ys):
            origin=Vector((x,y,162.+shoulder_shift));direction=Vector((0,0,-1))
            hits=[]
            for tr in (body_full,head):
                if tr is None:continue
                h=tr.ray_cast(origin,direction,36.)[0]
                if h is not None and h.z>128.+shoulder_shift:hits.append(h.z)
            if hits:body_sh_top[i,j]=max(hits)

    spine=np.asarray(sorted([norm(np.asarray(b['position'])).tolist() for n,b in bones.items() if n=='pelvis' or n.startswith('spine_')],key=lambda v:v[2]))
    centers=np.column_stack([np.interp(polar_z,spine[:,2],spine[:,axis]) for axis in [0,1]])

    # Base polar radius on bare torso + head (cast from OUTSIDE inward so inner caps never pollute!)
    bare_radius=np.full((len(polar_z),len(angles)),np.nan)
    for zi,z in enumerate(polar_z):
        cx,cy=centers[zi,0],centers[zi,1]
        for ai,a in enumerate(angles):
            ux,uy=np.cos(a),np.sin(a)
            origin=Vector((cx+ux*28.,cy+uy*28.,z))
            direction=Vector((-ux,-uy,0.))
            hits=[]
            for tr in (body_torso,head):
                if tr is None:continue
                h=tr.ray_cast(origin,direction,28.)
                if h[0] is not None:hits.append(28.-h[3])
            if hits:bare_radius[zi,ai]=max(hits)

    # Max plausible radial thickness per garment over bare skin (prevents stray collar/hem flare spikes)
    MAX_THICK={'':0.,'ue_st6_sleeves':1.1,'ue_field_sweater_charcoal':1.2,'ue_field_sweater':1.6,
               'ue_chainmail_shirt':1.6,'ue_work_jacket':2.6,'ue_blue_mage_robe':2.4,'ue_modern_kevlar_vest':5.8}
    MAX_REAR_THICK={**MAX_THICK,'ue_field_sweater':2.4,'ue_work_jacket':3.1,'ue_blue_mage_robe':5.2}

    for shirt,path in {'':None,**inputs['shirts']}.items():
        garments=[t for p in inputs.get('shirt_surfaces',{}).get(shirt,[path] if path else []) for t in [torso_bvh(p,True)] if t is not None]
        rear=body_rear.copy()
        max_th=MAX_THICK.get(shirt,3.0)
        max_rear_th=MAX_REAR_THICK.get(shirt,max_th)
        for garment in garments:
            g_rear=np.full_like(rear,np.nan)
            for i,x in enumerate(xs):
                for j,z in enumerate(zs):
                    hit=garment.ray_cast(Vector((x,-100,z)),Vector((0,1,0)),200)[0]
                    if hit is not None:
                        # Clamp extreme outliers relative to bare body rear
                        if np.isfinite(body_rear[i,j]):
                            g_rear[i,j]=max(hit.y,body_rear[i,j]-max_rear_th)
                        else:
                            g_rear[i,j]=hit.y
            g_rear=smooth_rear_spikes(g_rear)
            rear=np.fmin(rear,g_rear)

        # Subtle waistband allowance below z=104 without bloating bare/fitted shirts by bulky cargo pants
        guarded=rear.copy()
        low_z=zs<(104.+shoulder_shift)
        guarded[:,low_z]=guarded[:,low_z]-.18

        radius=bare_radius.copy()
        if garments:
            g_rad=np.full_like(radius,np.nan)
            for zi,z in enumerate(polar_z):
                cx,cy=centers[zi,0],centers[zi,1]
                for ai,a in enumerate(angles):
                    ux,uy=np.cos(a),np.sin(a)
                    origin=Vector((cx+ux*28.,cy+uy*28.,z))
                    direction=Vector((-ux,-uy,0.))
                    hits=[]
                    for tr in garments:
                        h=tr.ray_cast(origin,direction,28.)
                        if h[0] is not None:
                            r_val=28.-h[3]
                            allow_th=max_rear_th if uy<-.25 else max_th
                            if np.isfinite(bare_radius[zi,ai]):
                                r_val=min(r_val,bare_radius[zi,ai]+allow_th)
                            hits.append(r_val)
                    if hits:g_rad[zi,ai]=max(hits)
            g_rad=smooth_spikes_2d(g_rad,percentile_drop=True)
            radius=np.fmax(radius,g_rad)

        sh_top=body_sh_top.copy()
        if garments:
            g_top=np.full_like(sh_top,np.nan)
            for i,x in enumerate(sh_xs):
                for j,y in enumerate(sh_ys):
                    origin=Vector((x,y,162.+shoulder_shift));direction=Vector((0,0,-1))
                    hits=[]
                    for tr in garments:
                        h=tr.ray_cast(origin,direction,36.)[0]
                        if h is not None and h.z>128.+shoulder_shift:
                            z_val=h.z
                            if np.isfinite(body_sh_top[i,j]):
                                z_val=min(z_val,body_sh_top[i,j]+min(max_th,3.2))
                            hits.append(z_val)
                    if hits:g_top[i,j]=max(hits)
            g_top=smooth_spikes_2d(g_top,percentile_drop=True)
            sh_top=np.fmax(sh_top,g_top)

        key=rig+'_'+(shirt or 'bare');file=out/(key+'.npz')
        np.savez_compressed(file,xs=xs,zs=zs,rear=rear,guarded_rear=guarded,polar_z=polar_z,angles=angles,
                            radius=radius,centers=centers,sh_xs=sh_xs,sh_ys=sh_ys,sh_top=sh_top,shoulder_shift=shoulder_shift)
        index[key]=str(file);print('BACKPACK_SURFACE',key,flush=True)

(out/'frames.json').write_text(json.dumps(frames,indent=2));(out/'index.json').write_text(json.dumps(index,indent=2))
print('BACKPACK_SURFACES_COMPLETE',len(index),flush=True)
