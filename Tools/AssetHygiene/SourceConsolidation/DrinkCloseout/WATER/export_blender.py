"""Isolated Blender producer for the adopted water bottle and soda masters."""
from pathlib import Path
import hashlib
import json
import os
import sys
import bpy
from mathutils import Matrix, Vector

base = Path.cwd().resolve()
if base.parent.parent.name != 'DrinkFab-01a2cd38' or base.name != 'isolated':
    raise RuntimeError(base)
tool = Path(bpy.app.binary_path).resolve().parent
reads = set()
def guard(event, args):
    if event in ('subprocess.Popen', 'os.system', 'socket.connect'):
        raise PermissionError(event)
    if event != 'open' or isinstance(args[0], int):
        return
    p = Path(os.fsdecode(args[0])).resolve()
    if not p.is_relative_to(base):
        if not p.is_relative_to(tool) or any(flag in str(args[1]) for flag in 'wax+'):
            raise PermissionError(p)
        return
    reads.add(p.relative_to(base).as_posix())
sys.addaudithook(guard)
bpy.context.preferences.filepaths.file_preview_type='NONE'

def require(flag, detail):
    if not flag:
        raise RuntimeError(str(detail))

def load(project):
    path = base/project
    require(path.is_file() and path.resolve()==path, project)
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    require(not bpy.data.libraries, 'External .blend library')
    active = {n.image for o in bpy.context.scene.objects if o.type=='MESH'
              for mat in o.data.materials if mat and mat.node_tree
              for n in mat.node_tree.nodes if getattr(n,'image',None)}
    images = {}
    other = {}
    for img in list(bpy.data.images):
        if img.source != "FILE" or img.type in ("RENDER_RESULT","COMPOSITING"):
            continue
        if img not in active:
            other[img.name]=dict(original_name=Path(img.filepath).name,packed=bool(img.packed_file))
            if not img.packed_file:
                bpy.data.images.remove(img, do_unlink=True)
            continue
        require(img.packed_file is not None, (img.name, img.filepath))
        data = img.packed_file.data
        name = Path(img.filepath).name
        require(name in expected and data.startswith(b'\x89PNG\r\n\x1a\n'), (img.name, name))
        out = base/'Textures'/name
        original_sha = hashlib.sha256(data).hexdigest()
        if kind=='WATER':
            # The adopted UE label is newer than the studio image packed in the earlier master.
            data=out.read_bytes()
            replacement=bpy.data.images.load(str(out),check_existing=False)
            replacement.colorspace_settings.name=img.colorspace_settings.name
            replacement.pack()
            img.user_remap(replacement)
            bpy.data.images.remove(img,do_unlink=True)
            img=replacement
            img.name=name
        elif not out.exists():
            with out.open('xb') as f:
                f.write(data)
        require(out.read_bytes()==data, name)
        images[name] = {'sha256':hashlib.sha256(data).hexdigest(), 'dimensions':list(img.size),
                        'space':img.colorspace_settings.name, 'packed_source':original_sha,
                        'file':'Textures/'+name}
        img.filepath_raw='//Textures/'+name
    require(set(images)==set(expected), images)
    records[project]=dict(images=images, inactive=other, libraries=0, camera=getattr(bpy.context.scene.camera,'name',None),
                          meshNames=sorted(o.name for o in bpy.context.scene.objects if o.type=='MESH'),
                          unitScale=bpy.context.scene.unit_settings.scale_length)
    destination=base/('Local_'+project)
    require('FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(destination),copy=True,
            relative_remap=False),destination)
    return bpy.context.scene

def export(obj, can):
    scene=bpy.context.scene
    bpy.context.view_layer.update()
    verts = [Vector(v) for v in obj.bound_box]
    lo = Vector(tuple(min(v[i] for v in verts) for i in range(3)))
    hi = Vector(tuple(max(v[i] for v in verts) for i in range(3)))
    d = hi-lo
    mesh = obj.data
    mesh.calc_loop_triangles()
    details[obj.name] = dict(triangles=len(mesh.loop_triangles), materials=[m.name for m in mesh.materials],
                             size_cm=list(d*100), uv=[m.name for m in mesh.uv_layers])
    if can:
        radius=max(d.x,d.y)*.5
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=radius, depth=d.z, location=(lo+hi)*.5)
        collision=bpy.context.object
        collision.scale.x=d.x/(2*radius)
        collision.scale.y=d.y/(2*radius)
    else:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(lo+hi)*.5)
        collision=bpy.context.object
        collision.dimensions=d
        # Retain the original localization of the five distinct collision data blocks.
        seq=names.index(obj.name)
        collision.data.name='立方体'+('.%03d'%seq if seq else '')
        collision.data.uv_layers.active.name='UV贴图'
    collision.name='UCX_'+obj.name+'_00'
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    collision.select_set(True)
    bpy.context.view_layer.objects.active=obj
    options=dict(add_leaf_bones=False)
    if can:
        scene.unit_settings.system='METRIC'
        scene.unit_settings.scale_length=.01
        for part in (obj,collision):
            part.data.transform(Matrix.Scale(100,4))
            part.location *= 100
        options=dict(apply_scale_options='FBX_SCALE_ALL',bake_space_transform=True)
    dest=base/'Export'/(obj.name+'.fbx')
    require(not dest.exists(),dest)
    ok=bpy.ops.export_scene.fbx(filepath=str(dest), use_selection=True, object_types={'MESH'},
        global_scale=1, apply_unit_scale=True, axis_forward='-Y', axis_up='Z',
        mesh_smooth_type='FACE', use_mesh_modifiers=True, path_mode='STRIP', **options)
    require('FINISHED' in ok and dest.is_file(),dest)
    bpy.data.objects.remove(collision,do_unlink=True)

records={}
details={}
kind=sys.argv[sys.argv.index('--')+1]
if kind=='SODA':
    expected=['Color_4k.png','Roughness_4k.png','Metalness_4k.png']
    load('SodaCan_InventoryIcon.blend')
    load('SodaCan_Authored.blend')
    names=['SM_SodaCan']
elif kind=='WATER':
    expected=['T_MineralWater_Label.png']
    load('MineralWater_Authored.blend')
    names=['SM_MineralWater_'+s for s in ('Shell','Cap','Liquid','Full','Half')]
else:
    raise RuntimeError(kind)
for name in names:
    export(bpy.data.objects[name], kind=='SODA')
with (base/'generated.json').open('x',encoding='utf-8') as f:
    json.dump(dict(kind=kind, scenes=records, meshes=details, reads=sorted(reads), blender=bpy.app.version_string),
              f,ensure_ascii=False,indent=2)
