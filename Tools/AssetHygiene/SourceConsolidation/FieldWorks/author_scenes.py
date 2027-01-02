"""Re-export the retained author models without saving or touching the originals.
Blender background only. Never import into the game. Use a fresh physical work directory."""
from pathlib import Path
import sys,json,hashlib
import bpy
from mathutils import Matrix
args=sys.argv[sys.argv.index('--')+1:]
recipe,output=map(lambda s:Path(s).absolute(),args)
if output.exists() or output.resolve()!=output:raise RuntimeError('New physical output directory required')
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
output.mkdir(parents=True)
info=json.loads(recipe.read_bytes());proof={}
for src in info['masters']:
    file=Path(src['path'])
    if not file.is_file() or file.resolve()!=file or digest(file)!=src['sha256']:
        raise RuntimeError('Master identity changed: '+str(file))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if src['type']=='workshop':
        bpy.ops.wm.open_mainfile(filepath=str(file),load_ui=False,use_scripts=False)
    else:
        keys=set(x['name']for x in src['pieces'])
        with bpy.data.libraries.load(str(file),link=False) as (a,b):
            b.objects=[n for n in a.objects if n in keys or any(n.startswith('UCX_'+key+'_') for key in keys)]
        for ob in b.objects:
            bpy.context.scene.collection.objects.link(ob)
            ob.hide_render=False;ob.hide_viewport=False;ob.hide_set(False)
            ob.matrix_world=Matrix.Identity(4)
            if src['type']=='stone':ob.data.transform(Matrix.Scale(1.25,4))
            ob.data.update()
        bpy.context.view_layer.update()
    for piece in src['pieces']:
        name=piece['name']
        if Path(name).name!=name or name in proof:raise ValueError(name)
        bpy.ops.object.select_all(action='DESELECT')
        if src['type']=='workshop':
            col=bpy.data.collections.get(piece['collection'])
            if not col:raise ValueError(piece['collection'])
            meshes=[o for o in col.objects if o.type=='MESH']
            hulls=[]
        else:
            meshes=[bpy.data.objects[name]]
            hulls=[o for o in bpy.context.scene.objects if o.name.startswith('UCX_'+name+'_')]
            if len(hulls)!=piece['hulls']:raise ValueError((name,len(hulls),piece['hulls']))
        for ob in meshes+hulls:
            ob.hide_set(False);ob.select_set(True)
        bpy.context.view_layer.objects.active=meshes[-1]
        if len(bpy.context.selected_objects)!=len(meshes+hulls):raise ValueError(('Hidden geometry',name))
        triangles=sum(len(ob.data.loop_triangles) for ob in meshes)
        ucx=sum(len(ob.data.loop_triangles)for ob in hulls)
        if 'tris'in piece and (triangles!=piece['tris']or ucx!=piece['ucx_tris']):raise ValueError((name,triangles,ucx,piece))
        target=output/(name+'.fbx')
        axes=dict(axis_forward='-Y',axis_up='Z') if src['type']=='workshop' else {}
        result=bpy.ops.export_scene.fbx(filepath=str(target),use_selection=True,object_types={'MESH'},**axes,
              apply_unit_scale=True,apply_scale_options='FBX_SCALE_ALL',mesh_smooth_type='FACE',use_tspace=True,add_leaf_bones=False,
              bake_anim=False,path_mode='STRIP',use_custom_props=False)
        if 'FINISHED' not in result:raise RuntimeError(name)
        proof[name]=dict(objects=len(meshes),triangles=triangles,ucxTriangles=ucx,hulls=len(hulls),master=src['sha256'])
(output/'authored.json').write_text(json.dumps(dict(blender=bpy.app.version_string,files=proof),indent=2),encoding='utf-8')
