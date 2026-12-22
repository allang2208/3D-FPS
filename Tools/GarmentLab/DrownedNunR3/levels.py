"""Generate mesh-only skeletal clothing LODs using one shared family of PBR atlases."""
import bpy,bmesh,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from layout import A,E,groups
rig=bpy.data.objects['DN_FittingRig']
def focus(o):
    bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
base=[*bpy.data.collections['02 | Habit - double hems'].objects,*bpy.data.collections['03 | Iris, cord, bronze and frayed edges'].objects]
materials={}
for group in groups:
    mat=bpy.data.materials['DN3_'+group]
    # Geometry-only FBX. Keep the same three slot names while excluding packed texture copies.
    mat.use_nodes=False
    materials[group]=mat
records={}
for level in range(3):
    objects=[];counts={}
    for group in groups:
        pieces=[]
        for item in base:
            if item.data.materials[0]!=materials[group]:continue
            label=item.name.split(' | ')[0]
            if level==2 and label in ('Edge','Turned edge'):continue
            obj=item.copy();obj.data=item.data.copy()
            bpy.context.scene.collection.objects.link(obj);focus(obj)
            for m in list(obj.modifiers):obj.modifiers.remove(m)
            bm=bmesh.new();bm.from_mesh(obj.data)
            flat=[f for f in bm.faces if len(f.verts)>4]
            for f in flat:f.smooth=False
            if flat:bmesh.ops.triangulate(bm,faces=flat,ngon_method='BEAUTY')
            bm.to_mesh(obj.data);bm.free();obj.data.update()
            if level:
                mod=obj.modifiers.new('Reduced garment surface','DECIMATE')
                mod.decimate_type='COLLAPSE'
                mod.use_collapse_triangulate=True
                mod.ratio={'Devotional':(.64,.4),'Temple iris':(.52,.21),'Turned edge':(.33,.16),
                           'Orphrey':(.42,.20),'Edge':(.255,.12)}.get(label,(.401,.132))[level-1]
                bpy.ops.object.modifier_apply(modifier=mod.name)
            pieces.append(obj)
        focus(pieces[0])
        for ob in pieces:ob.select_set(True)
        bpy.ops.object.join()
        obj=pieces[0];obj.name='DN3_'+group+'_LOD'+str(level)
        obj.parent=rig
        mod=obj.modifiers.new('Rig','ARMATURE');mod.object=rig
        counts[group]=sum(len(f.vertices)-2 for f in obj.data.polygons)
        objects.append(obj)
    focus(rig)
    for ob in objects:ob.select_set(True)
    fn='DN_Dress_LOD'+str(level)+'.fbx'
    bpy.ops.export_scene.fbx(filepath=str(E/fn),use_selection=True,object_types={'MESH','ARMATURE'},add_leaf_bones=False,
        bake_anim=False,use_mesh_modifiers=False,apply_unit_scale=True,mesh_smooth_type='FACE',use_triangles=True,path_mode='STRIP')
    records[fn]=dict(garment_triangles=sum(counts.values()),sections=counts)
    print(fn,counts,sum(counts.values()),flush=True)
(A/'lods.json').write_text(json.dumps(records,indent=2))
