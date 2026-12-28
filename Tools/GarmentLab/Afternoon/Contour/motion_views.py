"""Static inspection photographs of the full skinned R8 assembly at the sampled actions."""
import sys,json,os,bpy,runpy,numpy as np
from pathlib import Path
from mathutils import Vector
directory=Path(os.environ['AF_REVIEW'])/sys.argv[sys.argv.index('--')+1]
wanted=sys.argv[sys.argv.index('--')+2:]
setup=Path(__file__).resolve().parents[1]/'Shell/render_scales.py'
sys.argv=['render_scales','--',str(directory/'Frames')]
stage=runpy.run_path(str(setup))
cam=stage['cam'];sc=stage['sc']
sc.cycles.samples=4
sc.render.resolution_x=sc.render.resolution_y=760
sc.render.resolution_percentage=100
sc.render.use_persistent_data=False
sc.view_settings.exposure=-.29
for l,power in zip(('key','fill','rim','grazing'),(195,89,154,0)):stage[l].data.energy=power
stage['sweep'].hide_render=True
rig=json.loads((Path(os.environ['DN_WORK'])/'Author/rig.json').read_bytes())
names=[bone['name'] for bone in rig['bones']]
poses=np.load(directory/'poses.npz')
records=[]
for ob in bpy.data.collections['WhiteDragon'].all_objects:
    if ob.type!='MESH':continue
    v=ob.data.vertices
    p=np.empty(len(v)*3,dtype='f');v.foreach_get('co',p)
    idx={q.index:names.index(q.name) for q in ob.vertex_groups}
    weights=np.array([(pt.index,idx[group.group],group.weight) for pt in v for group in pt.groups],dtype='f')
    ob.parent=None
    for mod in list(ob.modifiers):ob.modifiers.remove(mod)
    xyz=p.reshape(-1,3)*[100,-100,100]
    records.append((ob,np.column_stack([xyz,np.ones(len(p)//3)]),weights[:,0].astype(int),weights[:,1].astype(int),weights[:,2]))
for action in (wanted or poses.files):
    if action not in poses.files:continue
    T=poses[action]
    bounds=[]
    for ob,v,ids,bs,w in records:
        p=np.zeros((len(v),3))
        np.add.at(p,ids,np.einsum('ijk,ik->ij',T[bs],v[ids])*w[:,None])
        p*=[.01,-.01,.01]
        bounds.append([p.min(0),p.max(0)])
        ob.data.vertices.foreach_set('co',np.ascontiguousarray(p,'f').ravel())
        ob.data.update()
    bpy.context.view_layer.update()
    b=np.vstack(bounds);C=Vector((b.min(0)+b.max(0))*.5)
    cam.data.type='ORTHO';cam.data.ortho_scale=float(max(np.ptp(b,axis=0)))*1.17
    camera=(.41,-1,.12) if 'Death' not in action else (.48,-.57,1.)
    cam.location=C+Vector(camera).normalized()*4.5;stage['aim'](cam,C)
    sc.render.filepath=str(directory/'Frames'/(action+'.png'))
    bpy.ops.render.render(write_still=True)
