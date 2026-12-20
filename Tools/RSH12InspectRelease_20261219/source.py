"""Collect current RSh pose bases, grip meshes and weighted left arm in native armature metres."""
import sys,json,bpy,os
from pathlib import Path
import numpy as np
from mathutils import Matrix
T=Path(__file__).resolve().parent;P=T.parents[1];S=P/'SourceAssets';D=P/'Work'/T.name
D.mkdir(parents=True,exist_ok=True)
fg=S/'RSH12Foregrips20261004'
sys.path.insert(0,str(S/'RSH12InspectGrip20261004'))
from grip_scene import load,pose
models=json.loads((fg/'models.json').read_text())['parts']
def tris(me):
    me.calc_loop_triangles()
    return np.array([tuple(f.vertices) for f in me.loop_triangles],dtype='i')
def verts(ob,m):
    a=np.array(m)
    return np.array([v.co[:]for v in ob.data.vertices])@a[:3,:3].T+a[:3,3]
rig,d,_,meta=load()
names=list(rig.data.bones.keys());parents=d['parents']
ob=max((o for o in bpy.data.objects if o.type=='MESH' and o.parent==rig),key=lambda o:len(o.data.vertices),default=None)
if not ob:ob=max((o for o in bpy.data.objects if o.type=='MESH'),key=lambda o:len(o.data.vertices))
print('RIG',rig.name,np.array(rig.matrix_world).round(4),ob.name,len(ob.data.vertices),len(ob.vertex_groups),flush=True)
weight=np.zeros((len(ob.data.vertices),len(names)),'f')
indices={g.index:names.index(g.name) for g in ob.vertex_groups if g.name in names}
for v in ob.data.vertices:
    for g in v.groups:
        if g.group in indices:weight[v.index,indices[g.group]]=g.weight
weight/=np.maximum(1e-8,weight.sum(1,keepdims=True))
np.savez(D/'rig.npz',names=names,pa=[names.index(parents[n]) if parents[n] in names else -1 for n in names],
  rest=np.stack([np.array(rig.data.bones[n].matrix_local)for n in names]),co=verts(ob,rig.matrix_world.inverted()@ob.matrix_world),w=weight,
  tri=tris(ob.data),alignment=meta['alignment'],obj=np.array(rig.matrix_world))
(D/'inputs.json').write_text(json.dumps(dict(parents=parents,inspect=d['clips']['inspect'],idle=d['clips']['idle']['samples'][0])))
def collect(prof,kind,sample):
    result=pose(rig,d,prof,kind,sample)
    return np.stack([np.array(result[n]) for n in names])
for fam in ['vertical','canted','prism','angled']:
    prof=json.loads((fg/'Profiles'/(fam+'.json')).read_text())
    samples=d['clips']['inspect']['samples']
    idle=collect(prof,'idle',d['clips']['idle']['samples'][0])
    poses=np.array([collect(prof,'inspect',f) for f in samples])
    np.savez(D/(fam+'.npz'),p=poses,idle=idle,t=[f['time'] for f in samples])
    print('RSH',fam,len(samples),poses.shape,flush=True)
for key,part in models.items():
    bpy.ops.wm.open_mainfile(filepath=str(fg/'Exports'/('SM_RSH12_'+key+'_Editable.blend')),load_ui=False)
    grip=max([o for o in bpy.context.scene.objects if o.type=='MESH'],key=lambda o:len(o.data.vertices))
    m=Matrix(meta['alignment'])@Matrix(part['mount'])@grip.matrix_world
    v=verts(grip,m)
    np.savez(D/('grip_'+key+'.npz'),co=v,tri=tris(grip.data))
    print('GRIP',key,grip.name,v.min(0).round(3),v.max(0).round(3),flush=True)
