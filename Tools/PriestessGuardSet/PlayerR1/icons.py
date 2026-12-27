"""Production cutouts. Keep the R9 UVs and use the four-light plate studio."""
from pathlib import Path
import bpy,sys,os,json,gzip,numpy as np
from mathutils import Vector
project=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(project/'Tools/ArcaneTemplarSet'))
import at_standard_icons as studio
source=Path(os.environ['FPS_ART_PRODUCTION'])/'SourceAssets/Characters/PriestessGuardSet20261222'
out=source/'PlayerR1/Icons'
out.mkdir(parents=True,exist_ok=True)
src=source/'Stage2R9'
studio.clear_scene()
with bpy.data.libraries.load(str(src/'PriestessGuard_Jason_R9_LP.blend')) as (available,loaded):
    loaded.materials=[s for s in available.materials if s.startswith('PG_')]
def model(part):
    d=json.loads(gzip.decompress((src/'Authored'/(part+'.json.gz')).read_bytes()))
    v=np.array(d['positions'])
    t=np.array(d['triangles'])
    tm=np.array(d['triangle_materials'])
    mask=np.array([d['keys'][i]!='Proxy' for i in tm])
    b={r['name']:np.array(r['position']) for r in d['bones']}
    if part=='Cuirass':
        v=studio.lower_cuirass_arms_ue(d,23,5)
    if part=='Boots':
        mask &= studio.dominant_side_mask(d,'l')
        f=b['ball_l']-b['foot_l']
        f[2]=0
        f=studio.unit(f)
        v=(v-b['foot_l'])@np.vstack([np.cross(f,[0,0,1]),f,[0,0,1]]).T
    if part=='Gauntlets':
        for side in ('r','l'):
            w=b['hand_'+side]
            f=studio.unit(b['middle_01_'+side]-w)
            u=b['pinky_01_'+side]-b['index_01_'+side]
            u=studio.unit(u-f*np.dot(u,f))
            dorsal=np.cross(f,u)
            sm=studio.dominant_side_mask(d,side)
            mean=lambda s:v[np.unique(t[sm&(tm==d['keys'].index(s))])].mean(0)
            if (mean('Plate')-mean('Leather'))@dorsal<0:dorsal*=-1
            x=np.cross(dorsal,f)
            if x@u>0:break
        v=(v-w)@np.vstack([x,dorsal,f]).T
        mask &= sm
    mats={'PG_'+s:bpy.data.materials['PG_'+s] for s in d['keys'] if s!='Proxy'}
    d['material_slots']=['PG_'+s for s in d['keys']]
    studio.VALID_SLOTS=set(mats)
    ob=studio.import_ue_mesh_true_blender(part,d,mats,v,mask)
    ob.data.polygons.foreach_set('use_smooth',np.ones(mask.sum(),bool))
    if part in ('Helmet','Legs'):
        normals=np.array(d['normals'])[mask]*[1,-1,1]
        ob.data.normals_split_custom_set(normals.reshape(-1,3).tolist())
    return ob

def shoot(part,angle,w,h):
    ob=model(part)
    sc=bpy.context.scene
    points=np.array([tuple(q.co) for q in ob.data.vertices])
    center=Vector((points.max(0)+points.min(0))*.5)
    span=float(np.ptp(points,axis=0).max())
    cd=bpy.data.cameras.new('Icon')
    cd.type='ORTHO'
    cd.clip_start=.001
    cam=bpy.data.objects.new('PlateStudio',cd)
    sc.collection.objects.link(cam)
    sc.camera=cam
    cam.location=center+Vector(angle).normalized()*span*3
    cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
    axes=cam.rotation_euler.to_matrix()
    xy=points@np.array(axes)
    center=Vector((xy.min(0)+xy.max(0))*.5)
    cam.location=axes@(center+Vector((0,0,span*3)))
    cd.ortho_scale=max(np.ptp(xy[:,0])*max(1,h/w),np.ptp(xy[:,1])*max(1,w/h))/.916
    lamps=[]
    for offset,energy,size,rgb in [
        ((-.85,.72,1.45),38,1.25,(1,.98,.95)),((.92,.14,1.25),19,1.65,(.88,.93,1)),
        ((.88,.65,-.82),28,.95,(.94,.97,1)),((-.88,.55,-.82),22,1,(.92,.95,1))]:
        ld=bpy.data.lights.new('Softbox','AREA')
        ld.energy=energy*span*span
        ld.size=size*span
        ld.color=rgb
        lamp=bpy.data.objects.new(ld.name,ld)
        sc.collection.objects.link(lamp)
        lamp.location=axes@(center+Vector(offset)*span)
        lamp.rotation_euler=(axes@center-lamp.location).to_track_quat('-Z','Y').to_euler()
        lamps.append(lamp)
    sc.world=bpy.data.worlds.new('Silver')
    sc.world.color=(.13,.14,.16)
    sc.render.resolution_x=w
    sc.render.resolution_y=h
    sc.render.resolution_percentage=100
    sc.view_settings.exposure=.38
    sc.cycles.samples=96
    sc.render.filepath=str(out/('ue_priestess_guard_'+part.lower()+'.png'))
    bpy.ops.render.render(write_still=True)
    for obj in [cam,ob,*lamps]:bpy.data.objects.remove(obj,do_unlink=True)
for args in [('Helmet',(.65,-1,.12),320,320),('Cuirass',(.15,-1,.09),480,480),
             ('Legs',(.08,-1,.05),320,480),('Gauntlets',(-.36,-1,.08),320,320),('Boots',(.58,-1,.36),320,480)]:
    shoot(*args)
