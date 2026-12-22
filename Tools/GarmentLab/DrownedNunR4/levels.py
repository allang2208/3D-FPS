"""Author four externally textured, dressed skeletal FBX meshes. Base scene stays untouched."""
import bpy,bmesh,sys,json,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from layout import A,E,groups
groups=['00_Body']+groups
rig=bpy.data.objects['DN_FittingRig']
def focus(obj):
    bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
base=[bpy.data.objects['DN4_DressedBody'],*bpy.data.collections['02 | Habit - double hems'].objects,*bpy.data.collections['03 | Iris, cord, bronze and frayed edges'].objects]
for key in groups:
    mat=bpy.data.materials['DN4_'+key]
    mat.use_nodes=False
bones={b.name for b in rig.data.bones}
def clean_weights(obj):
    allowed={g.index:g for g in obj.vertex_groups if g.name in bones}
    for v in obj.data.vertices:
        weights=sorted(((wg.weight,wg.group) for wg in v.groups if wg.group in allowed and wg.weight>0.),reverse=True)
        if not weights:raise RuntimeError('Unbound vertex on '+obj.name)
        total=sum(x for x,i in weights[:4])
        for _,group in weights[4:]:allowed[group].remove([v.index])
        if len(weights)>4 or abs(1.-total)>.00002:
            for x,i in weights[:4]:allowed[i].add([v.index],x/total,'REPLACE')
levels={}
ratios={'DN4_DressedBody':(.52,.22,.093),'Devotional':(.59,.281,.13),'Temple iris':(.56,.259,.140),
        'Turned edge':(.397,.215,.10),'Orphrey':(.43,.23,.12),'Edge':(.212,.12,.06)}
for lod in range(4):
    counts={};obs=[]
    for group in groups:
        for item in base:
            if item.data.materials[0].name!='DN4_'+group:continue
            label=item.name.split(' | ')[0]
            if lod>=2 and label=='Edge':continue
            if lod>=3 and label in ['Turned edge','Orphrey']:continue
            obj=item.copy();obj.data=item.data.copy()
            bpy.context.scene.collection.objects.link(obj);focus(obj)
            for mod in list(obj.modifiers):obj.modifiers.remove(mod)
            # Match the GLB tangent triangulation on the large pendant cap ngons.
            bm=bmesh.new();bm.from_mesh(obj.data)
            caps=[f for f in bm.faces if len(f.verts)>4]
            for f in caps:f.smooth=False
            if caps:bmesh.ops.triangulate(bm,faces=caps,ngon_method='BEAUTY')
            bm.to_mesh(obj.data);bm.free();obj.data.update()
            if lod:
                mod=obj.modifiers.new('LOD edge collapse','DECIMATE')
                mod.ratio=ratios.get(label,(.537,.241,.098))[lod-1]
                mod.use_collapse_triangulate=True
                bpy.ops.object.modifier_apply(modifier=mod.name)
            counts[group]=counts.get(group,0)+sum(len(f.vertices)-2 for f in obj.data.polygons)
            obs.append(obj)
    obj=obs[0];focus(obj)
    for ob in obs:ob.select_set(True)
    bpy.ops.object.join()
    obj.name='SK_DrownedNun_R4_LOD'+str(lod);obj.data.name=obj.name
    obj.parent=rig;clean_weights(obj)
    mod=obj.modifiers.new('Rig','ARMATURE');mod.object=rig
    focus(rig);obj.select_set(True)
    filename=obj.name+'.fbx'
    bpy.ops.export_scene.fbx(filepath=str(E/filename),use_selection=True,object_types={'MESH','ARMATURE'},
         add_leaf_bones=False,bake_anim=False,use_mesh_modifiers=False,apply_unit_scale=True,mesh_smooth_type='FACE',
         use_triangles=True,use_tspace=True,path_mode='STRIP')
    levels[filename]=dict(triangles=sum(counts.values()),sections=counts)
    print(filename,levels[filename],flush=True)
(A/'lods.json').write_text(json.dumps(levels,indent=2))
