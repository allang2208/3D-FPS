"""Build a centimetre-space mesh set for UE from the approved V4 master."""
from pathlib import Path
import bpy, bmesh, json, math
from mathutils import Matrix

project=Path(__file__).resolve().parents[3]
src=(project/'Content').resolve().parent/'ArtProduction/SourceAssets/Monsters/MagicCrystalObelisk'
out=src/'UE5_V4_20261212/FBX'
out.mkdir(exist_ok=True,parents=True)
bpy.ops.wm.open_mainfile(filepath=str(src/'EyeRimV4_20261212/BlenderMaster/MagicCrystalObelisk_EyeRim_V4.blend'),load_ui=False)
bpy.context.preferences.edit.use_global_undo=False
bpy.context.scene.unit_settings.scale_length=.01
bpy.context.view_layer.update()
objects={int(o.name[:2]):o for o in bpy.context.scene.objects if o.type=='MESH' and o.name[:2].isdigit()}
window='M_Sapphire_SoulWindow'
groups={
    'Foot':[1,2,3], 'Body':[4,5,6,8], 'CrystalWindow':[4,5],
    'Iris':[7], 'Drift':[9], 'Miners':[10,11,12], 'Mist':[13]
}
def select(items):
    bpy.ops.object.select_all(action='DESELECT')
    for o in items:o.select_set(True)
    bpy.context.view_layer.objects.active=items[0]

def extract(i,role):
    ref=objects[i]
    me=ref.data.copy()
    ob=bpy.data.objects.new('Export_'+role,me)
    bpy.context.scene.collection.objects.link(ob)
    # The -Y-facing master is rotated +90 around Z before the FBX handedness change.
    me.transform(Matrix.Rotation(math.pi/2,4,'Z')@Matrix.Scale(100.,4)@ref.matrix_world)
    bm=bmesh.new();bm.from_mesh(me)
    if i in (4,5):
        remove=[f for f in bm.faces if (me.materials[f.material_index].name==window)!=(role=='CrystalWindow')]
        bmesh.ops.delete(bm,geom=remove,context='FACES')
    bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>3])
    bm.to_mesh(me);bm.free();me.update()
    if not me.uv_layers:me.uv_layers.new(name='UVMap')
    me.uv_layers[0].name='UVMap'
    me.uv_layers.active_index=0
    if 'Tint' not in me.color_attributes:
        c=me.color_attributes.new(name='Tint',type='FLOAT_COLOR',domain='POINT')
        for val in c.data:val.color=(1,1,1,1)
    me.color_attributes.active_color=me.color_attributes['Tint']
    me.color_attributes.render_color_index=me.color_attributes.find('Tint')
    return ob

manifest={}
for key,group in groups.items():
    chunks=[extract(i,key) for i in group]
    select(chunks)
    if len(chunks)>1:bpy.ops.object.join()
    bpy.ops.object.material_slot_remove_unused()
    body=chunks[0]
    name='SM_MCO_'+key
    body.name=name; body.data.name=name
    record=manifest[key]={'slots':[m.name for m in body.data.materials],'lods':[]}
    for lod,ratio in enumerate((1.,.56,.265,.115)):
        ob=body.copy();ob.data=body.data.copy()
        bpy.context.scene.collection.objects.link(ob)
        select([ob])
        if lod:
            dec=ob.modifiers.new('Reduction','DECIMATE')
            dec.ratio=ratio if key not in ('Body','CrystalWindow') else (.8,.56,.35)[lod-1]
            dec.use_collapse_triangulate=True
            bpy.ops.object.modifier_apply(modifier=dec.name)
        file=name+f'_LOD{lod}.fbx'
        bpy.ops.export_scene.fbx(filepath=str(out/file),use_selection=True,object_types={'MESH'},
            global_scale=1.,apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',
            axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',use_tspace=True,
            use_triangles=True,colors_type='SRGB',bake_anim=False,path_mode='STRIP')
        record['lods'].append({'file':file,'tris':sum(len(f.vertices)-2 for f in ob.data.polygons)})
        bpy.data.objects.remove(ob,do_unlink=True)
    print('UE PART',key,record,flush=True)
(out/'meshes.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
