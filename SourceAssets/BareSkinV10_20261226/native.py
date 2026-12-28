"""Blender 5.1 source. Retains existing armature and all four original UV layer names."""
from pathlib import Path
import bpy,numpy as np
R=Path(__file__).resolve().parent;P=R.parents[1]
d=np.load(R/'Master/M4_native.npz')
bpy.ops.wm.open_mainfile(filepath=str(P/'SourceAssets/ModularOutfit20260925/BarePalmV7/Editable/M4_BareArmsV7.blend'),load_ui=False)
bpy.context.preferences.filepaths.save_version=0
ob=bpy.data.objects['M4_BareArmsV6'];arm=ob.parent
assert np.allclose(np.asarray(ob.matrix_world),np.eye(4),atol=1.e-5)
assert bpy.context.mode=='OBJECT'
uvnames=list(ob.data.uv_layers.keys())
me=bpy.data.meshes.new('M4 Bare arms V10')
p=d['p']*[.01,-.01,.01];t=d['tri'];n=d['normal']*[1,-1,1];uv=d['uv']
fn=np.cross(p[t[:,1]]-p[t[:,0]],p[t[:,2]]-p[t[:,0]])
if (fn*n.mean(1)).sum()<0:t=t[:,::-1];n=n[:,::-1];uv=uv[:,::-1]
me.from_pydata(p.tolist(),[],t.tolist());me.update()
ob.data=me
for i,name in enumerate(uvnames):
    layer=me.uv_layers.new(name=name)
    tex=uv[:,:,i].copy();tex[:,:,1]=1-tex[:,:,1]
    layer.data.foreach_set('uv',tex.astype('f').ravel())
me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
for poly,g in zip(me.polygons,d['region']):
    poly.use_smooth=True
me.normals_split_custom_set(n.reshape(-1,3).tolist())
with bpy.data.libraries.load(str(R/'Master/Hands_V10.blend'),link=False) as (src,dst):
    dst.materials=['Skin V10']
mat=dst.materials[0]
for node in mat.node_tree.nodes:
    if node.type=='NORMAL_MAP':node.uv_map=uvnames[0]
for role in ['UpperArm','Forearm','Hand']:
    mm=mat.copy();mm.name='V10_'+role;me.materials.append(mm)
for poly,g in zip(me.polygons,d['region']):poly.material_index=int(g)
ob.vertex_groups.clear()
groups={}
for i,(names,weights) in enumerate(zip(d['bone'],d['weight'])):
    for b,w in zip(names,weights):
        if w<=0:continue
        name=str(b)
        if name not in groups:
            assert name in arm.data.bones,name
            groups[name]=ob.vertex_groups.new(name=name)
        groups[name].add([i],float(w),'REPLACE')
ob.shape_key_add(name='Basis',from_mix=False)
for k in d.files:
    if k.startswith('JC_'):
        sk=ob.shape_key_add(name=k,from_mix=False);sk.value=0.
        sk.data.foreach_set('co',(p+d[k]*[.01,-.01,.01]).astype('f').ravel())
assert len(me.polygons)==37086 and len(groups)>25 and sum(k.value for k in me.shape_keys.key_blocks[1:])==0
assert any(m.type=='ARMATURE' and m.object==arm for m in ob.modifiers)
ob['surface_revision']='V10';ob['units']='m'
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(R/'Master/M4_BareArmsV10.blend'))
print('V10 native',len(me.vertices),len(me.polygons),len(groups),len(me.shape_keys.key_blocks),uvnames)
