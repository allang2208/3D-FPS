"""Photograph the saved outfit and the original action keys. Scene changes are in-memory only."""
from pathlib import Path
from mathutils import Vector
from math import radians, sin, cos
import sys, os, json, runpy, bpy
import numpy as np

dest, *views = sys.argv[sys.argv.index('--')+1:]
kit = Path(__file__).resolve().parents[1]
out = Path(dest)
source = Path(os.environ['DN_WORK'])/'Author'
sys.argv = ['render_scales','--',dest]
stage = runpy.run_path(str(kit/'Shell/render_scales.py'))
sc = stage['sc']
cam = stage['cam']
if os.environ.get('AF_DEVICE') == 'OPTIX':
    pref = bpy.context.preferences.addons['cycles'].preferences
    pref.compute_device_type='OPTIX'
    pref.refresh_devices()
    if any(d.type=='OPTIX' for d in pref.devices):
        for d in pref.devices:d.use=d.type=='OPTIX'
        sc.cycles.device='GPU'
sc.cycles.max_bounces=5
sc.cycles.adaptive_threshold=.015
sc.view_settings.exposure=-.32
stage['sky'].inputs[1].default_value=.31
lights=[stage[k] for k in ('key','fill','rim','grazing')]
positions=[l.location.copy()for l in lights]
for l,E in zip(lights,(179,78,170,0)):l.data.energy=E
# Same targets, focal length and lights for both model revisions. Blender coordinates in metres.
shots={
    'silhouette':stage['shots']['silhouette'][:6],
    'skirt':stage['shots']['skirt'][:6],
    'portrait':stage['shots']['portrait'][:6],
    'back':((0,.024,1.055),151,4,1.245,1240,1580),
    'crouch':((.03,.07,.57),-51,9,1.71,1480,1300,'CrouchWalk',195),
    'hip':((.068,.105,.56),-68,3,.916,1480,1000,'CrouchWalk',195),
    'kneel':((0,-.036,.59),-39,6,1.25,1200,1490,'Death',22),
    'fold':((-.025,.028,.283),-67,6,1.142,1450,966,'Death',22),
    'fall':((0,-.34,.107),105,39,2.19,1680,1008,'Death',84),
    'slide':((.033,.006,.56),-54,9,1.925,1570,1220,'SlideIn',55),
    'rise':((.02,.108,.433),41,12,1.88,1510,1060,'StandUp',28),
    'run':((.03,-.043,.895),31,2,1.34,1170,1720,'JumpRunStart',25),
    'balance':((0,.316,.90),-30,19,1.65,1420,1290,'Knockdown',18),
    'lift':((0,.337,1.080),142,29,.93,1460,1070,'Knockdown',18),
}
rig=json.loads((source/'rig.json').read_bytes())
names=[b['name']for b in rig['bones']]
tracks=np.load(source/'Tracks/all.npz')
meshes=[]
def prepare():
    # Use the exported armature groups on the saved garment and R2 head. No donor body is rendered.
    stage['arm_pose'](False)
    for ob in list(bpy.data.collections['WhiteDragon'].all_objects):
        if ob.type!='MESH':continue
        v=ob.data.vertices
        arr=np.empty(len(v)*3,dtype='f')
        v.foreach_get('co',arr)
        bones={grp.index:names.index(grp.name)for grp in ob.vertex_groups}
        ws=np.array([(pt.index,bones[g.group],g.weight) for pt in v for g in pt.groups],dtype='f')
        ob.parent=None
        for mod in list(ob.modifiers):ob.modifiers.remove(mod)
        p=arr.reshape(-1,3)*[100,-100,100]
        meshes.append((ob,np.c_[p,np.ones(len(v))],ws[:,0].astype(int),ws[:,1].astype(int),ws[:,2]))
def apply(T):
    lo=1.
    for ob,v,idx,bones,wt in meshes:
        p=np.zeros((len(v),3))
        np.add.at(p,idx,np.einsum('ijk,ik->ij',T[bones],v[idx])*wt[:,None])
        p*=[.01,-.01,.01]
        lo=min(lo,p[:,2].min())
        ob.data.vertices.foreach_set('co',np.ascontiguousarray(p,'f').ravel())
        ob.data.update()
    bpy.context.view_layer.update()
    return lo
active=None
for label in sorted(views,key=lambda key:len(shots[key])):
    aim,yaw,elev,span,W,H,*key=shots[label]
    target=Vector(aim)
    if key:
        if not meshes:prepare()
        if key!=active:
            low=apply(tracks[key[0]][key[1]])
            active=key
        # Preserve the complete hem in the photograph, even when it falls below the motion origin.
        stage['sweep'].location.z={'kneel':-.030,'fall':-.077,'crouch':-.066,'rise':-.029}.get(label,0.)
        stage['sweep'].rotation_euler.z=radians(yaw)
        stage['sweep'].scale.x=3.
        stage['sweep'].scale.y=1. if label in ('fall','fold','hip') else 2.45
        stage['sweep'].hide_render=label in ('hip','fold')
        pivot=Vector((0,0,1.19))
        for light,pos in zip(lights,positions):
            light.location=pos+target-pivot
            stage['aim'](light,target)
        # Give the grazing light a clear path to the moving silhouette without
        # lighting the far cyclorama directly behind the face.
        if label in ('kneel','crouch','slide','rise','run'):
            from mathutils import Matrix
            lights[2].location=target+Matrix.Rotation(radians(yaw),3,'Z')@(positions[2]-pivot)
            stage['aim'](lights[2],target)
    else:
        stage['arm_pose'](label=='silhouette')
        stage['sweep'].hide_render=label!='silhouette'
    d=cam.data.lens*span/cam.data.sensor_width
    a=radians(yaw);b=radians(elev)
    cam.location=target+d*Vector((sin(a)*cos(b),-cos(a)*cos(b),sin(b)))
    stage['aim'](cam,target)
    sc.render.resolution_x=W;sc.render.resolution_y=H
    sc.render.filepath=str(out/(label+'.png'))
    print('PHOTO',label,key,sc.cycles.device,flush=True)
    bpy.ops.render.render(write_still=True)
