"""Background Blender production. Only staged author files and this script are needed."""
import bpy,bmesh,math,sys,types,ast,json,hashlib,struct
from mathutils import Vector
from pathlib import Path
P=Path(__file__).resolve().parent
TAG=sys.argv[sys.argv.index('--')+1]
def load_master(name):
    bpy.ops.wm.open_mainfile(filepath=str(P/name),load_ui=False,use_scripts=False)
    return {o.name:o for o in bpy.context.scene.objects if o.type=="MESH"}
def report(obj):
    ob=obj.data
    h=hashlib.sha256()
    for v in ob.vertices:
        h.update(struct.pack('<3f',*v.co))
    for face in ob.polygons:
        h.update(struct.pack('<%dI'%(len(face.vertices)+2),face.material_index,len(face.vertices),*face.vertices))
    return dict(vertices=len(ob.vertices),faces=len(ob.polygons),geometry=h.hexdigest(),
                materials=[v.name for v in ob.materials],materialGraphs=[dict(nodes=len(v.node_tree.nodes),links=len(v.node_tree.links)) for v in ob.materials if v.node_tree],
                center=[round(x,6) for x in obj.location],rotation=[round(x,6) for x in obj.rotation_euler])
def signatures(objs):
    return {k:report(v) for k,v in sorted(objs.items())}
if TAG=='SULFUR':
    objs=load_master('SM_SulfurCake.blend')
    obj=objs['SM_SulfurCake']
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    for lod in ('','_LOD1'):
        if lod:obj.modifiers.new('Dec','DECIMATE').ratio=.45
        bpy.ops.export_scene.fbx(filepath=str(P/('SM_SulfurCake'+lod+'.fbx')),use_selection=True,
            global_scale=1.,apply_unit_scale=True,apply_scale_options='FBX_SCALE_ALL',axis_forward='-Y',
            axis_up='Z',use_mesh_modifiers=True,mesh_smooth_type='FACE',colors_type='SRGB',object_types={'MESH'},add_leaf_bones=False)
    result=signatures(objs)
elif TAG=='CRYSTAL':
    objs=load_master('MagicCrystalOre_Master.blend')
    FBX_DIR=P
    f=P/'author_magic_crystal_items_blender.py'
    fn,=[n for n in ast.parse(f.read_bytes()).body if isinstance(n,ast.FunctionDef) and n.name=='export_ore_lods']
    exec(compile(ast.Module(body=[fn],type_ignores=[]),str(f),'exec'))
    lods=export_ore_lods(objs['SM_MagicCrystalOre'])
    result=dict(sources=signatures(objs),lodTriangles=[v['tris'] for v in lods.values()])
elif TAG=='METALS':
    # Load definitions only. Original publication targets and scene setup at module level are excluded.
    f=P/'render_unified_ingot_icons_v2.py'
    defs=[d for d in ast.parse(f.read_bytes()).body if isinstance(d,ast.FunctionDef) and d.name in ('srgb','clear_scene','build_ingot_mesh','build_metal_material')]
    studio=types.SimpleNamespace()
    studio.__dict__.update(bpy=bpy,bmesh=bmesh,math=math,Vector=Vector)
    exec(compile(ast.Module(body=defs,type_ignores=[]),str(f),'exec'),studio.__dict__)
    f=P/'author_additional_refining.py'
    body=f.read_text(encoding='utf-8-sig')
    section=body[body.index('bars = []'):body.index('bpy.context.preferences.filepaths.save_version')]
    studio.render_topdown_icon=lambda *args: None
    out=P
    studio.clear_scene()
    exec(compile(section,str(f),'exec'))
    fresh=signatures({o.name:o for o in bpy.context.scene.objects if o.type=='MESH'})
    bpy.ops.wm.save_as_mainfile(filepath=str(P/'RefiningGeometry.blend'),compress=True)
    master=signatures(load_master('AdditionalRefining.blend'))
    result=dict(produced=fresh,authored=master,equal=fresh==master)
else: raise ValueError(TAG)
with (P/'source.json').open('x',encoding='utf8')as f:json.dump(result,f,indent=2)
