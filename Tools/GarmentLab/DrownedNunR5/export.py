"""Export the game skeleton without Blender-only controls. Same bone order on all LODs and cages."""
from pathlib import Path
import sys,json,bpy,bmesh
from mathutils import Matrix
sys.path.insert(0,str(Path(__file__).parent))
from material import configure,rig,focus,groups,a,e
configure(False)
sc=bpy.context.scene
proxies=bpy.data.collections['04 | Physics cages - exclude from GLB']
base=[bpy.data.objects['DN5_DressedBody'],*bpy.data.collections['02 | Habit - double hems'].objects,*bpy.data.collections['03 | Iris, cord, bronze and frayed edges'].objects]
rig.animation_data_clear()
for pb in rig.pose.bones:
    for c in list(pb.constraints):pb.constraints.remove(c)
    pb.matrix_basis=Matrix.Identity(4)
for col in rig.data.collections:col.is_visible=True
focus(rig)
bpy.ops.object.mode_set(mode='EDIT')
for b in list(rig.data.edit_bones):
    if b.name.startswith('CTRL_'):rig.data.edit_bones.remove(b)
bpy.ops.object.mode_set(mode='OBJECT')
rig.name='Armature'
bones={b.name for b in rig.data.bones}
def limit(obj):
    for g in list(obj.vertex_groups):
        if g.name not in bones:obj.vertex_groups.remove(g)
    groups=list(obj.vertex_groups)
    for v in obj.data.vertices:
        weights=sorted(((g.weight,g.group) for g in v.groups if g.weight>0.),reverse=True)
        total=sum(x for x,j in weights[:4])
        for _,j in weights[4:]:groups[j].remove([v.index])
        if total>0 and (len(weights)>4 or abs(total-1.)>.000001):
            for x,j in weights[:4]:groups[j].add([v.index],x/total,'REPLACE')
def attach(obj):
    obj.parent=rig
    arm=obj.modifiers.new('Rig','ARMATURE');arm.object=rig
def join(obs,label):
    active=obs[0];focus(active)
    for item in obs:item.select_set(True)
    if len(obs)>1:bpy.ops.object.join()
    active.name=label;active.data.name=label;active.parent=rig
    return active
ratios={'DN5_DressedBody':(.52,.22,.093),'Devotional':(.59,.281,.13),'Temple iris':(.56,.259,.140),
        'Turned edge':(.397,.215,.10),'Orphrey':(.43,.23,.12),'Edge':(.212,.12,.06)}
def cut(item,lod):
    label=item.name.split(' | ')[0]
    if lod>=2 and label=='Edge':return None
    if lod>=3 and label in ['Turned edge','Orphrey']:return None
    obj=item.copy();obj.data=item.data.copy()
    sc.collection.objects.link(obj);focus(obj)
    for mod in list(obj.modifiers):obj.modifiers.remove(mod)
    if label!='DN5_DressedBody':
        bm=bmesh.new();bm.from_mesh(obj.data)
        caps=[f for f in bm.faces if len(f.verts)>4]
        for f in caps:f.smooth=False
        if caps:bmesh.ops.triangulate(bm,faces=caps,ngon_method='BEAUTY')
        bm.to_mesh(obj.data);bm.free();obj.data.update()
    if lod:
        mod=obj.modifiers.new('LOD simplification','DECIMATE')
        mod.ratio=ratios.get(label,(.537,.241,.098))[lod-1]
        mod.use_collapse_triangulate=True
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return obj
def make(lod):
    obs=[];counts={}
    for k in groups:
        items=[]
        for item in base:
            if item.data.materials[0].name!='DN5_'+k:continue
            obj=cut(item,lod)
            if obj:items.append(obj)
        result=join(items,'DN5_'+k+'_L'+str(lod))
        counts[k]=sum(len(f.vertices)-2 for f in result.data.polygons)
        limit(result);obs.append(result)
    return obs,counts
lod0,facts=make(0)
for o in lod0:attach(o)
for full,tag in [(True,'Fitted'),(False,'DressOnly')]:
    focus(rig)
    for ob in (lod0 if full else lod0[1:]):ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(e/('DrownedNun_'+tag+'_R5.glb')),export_format='GLB',
        use_selection=True,export_apply=True,export_skins=True,export_animations=False,
        export_def_bones=False,export_tangents=True,export_yup=True)
for o in lod0:
    for mod in list(o.modifiers):o.modifiers.remove(mod)
# Convert meters to real centimeters in a disposable export scene only.
sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=.01
mult=Matrix.Scale(100.,4)
rig.data.transform(mult)
proxies.hide_viewport=False
bpy.context.view_layer.update()
def fbx(name,obs):
    focus(rig)
    for ob in obs:ob.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(e/name),use_selection=True,object_types={'MESH','ARMATURE'},
        add_leaf_bones=False,bake_anim=False,use_mesh_modifiers=False,apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_UNITS',use_armature_deform_only=False,
        mesh_smooth_type='FACE',use_triangles=True,use_tspace=True,path_mode='STRIP')
for ob in proxies.objects:ob.data.transform(mult)
fbx('DN_PhysicsCages_R5.fbx',list(proxies.objects))
for k in groups:bpy.data.materials['DN5_'+k].use_nodes=False
levels={}
for lod in range(4):
    obs,counts=(lod0,facts) if lod==0 else make(lod)
    label='SK_DrownedNun_R5_LOD'+str(lod)
    obj=join(obs,label);obj.data.transform(mult);attach(obj)
    fbx(label+'.fbx',[obj])
    levels[label]=dict(triangles=sum(counts.values()),sections=counts)
    print(label,levels[label],flush=True)
(a/'lods.json').write_text(json.dumps(dict(levels=levels,materials=groups,fbx_units='cm',glb_units='m',
    joint_count=len(bones),animation=False,controls='FK + baked helpers when animated. No CTRL_ in game outputs.'),indent=2))
