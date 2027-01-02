"""Private Blender worker. All accepted inputs live inside input/. Never load UE packages here."""
from pathlib import Path
import os, sys, json, hashlib
import bpy
import numpy as np
from mathutils import Matrix
from io_scene_fbx import export_fbx_bin
import base64, zlib

ROOT = Path.cwd().resolve()
RUNTIME = Path(bpy.app.binary_path).resolve().parent
INPUT, OUT = ROOT/'input', ROOT/'product'
if ROOT.parent.name != 'RoastPairs-01a2cd38' or Path(__file__).resolve().parent != INPUT:
    raise RuntimeError('Run rebuild.py from the project root')
reads = set()

def guard(kind,args):
    if kind in ('socket.connect','os.system','subprocess.Popen'):
        raise PermissionError(kind)
    if kind == 'open' and args and not isinstance(args[0], int):
        p = Path(os.fsdecode(args[0])).resolve()
        if p.is_relative_to(INPUT):
            reads.add(p.name)
        elif not (p.is_relative_to(ROOT) or p.is_relative_to(RUNTIME)):
            raise PermissionError(str(p))

def require(value,detail):
    if not value:
        raise RuntimeError(detail)

def save(path,obj):
    with path.open('x',encoding='utf8') as f:
        json.dump(obj,f,ensure_ascii=False,indent=2)

sys.addaudithook(guard)
spec = json.loads((INPUT/'entry.json').read_bytes())
layer = json.loads((INPUT/'normal_delta.json').read_bytes())
delta = np.frombuffer(zlib.decompress(base64.b64decode(layer['differences'])),dtype='<i2').reshape((-1,3))
base = spec['base']
stages = {}
for mode in ['Raw','Roasted']:
    stem = mode+base
    name = 'SM_'+stem
    source = INPUT/(stem+'_Editable.blend')
    require(source.is_file() and source.resolve().parent==INPUT,source)
    reads.add(source.name)
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
    bpy.context.preferences.filepaths.save_version=0
    obj, = [o for o in bpy.context.scene.objects if o.type=='MESH']
    mesh = obj.data
    require(not bpy.data.libraries and not obj.modifiers and not obj.parent,stem)
    require(obj.name==name and len(mesh.uv_layers)==1 and mesh.has_custom_normals,stem)
    require(len(mesh.materials)==1 and len(mesh.loops)==len(mesh.polygons)*3,name)
    trans = [list(row) for row in obj.matrix_world]
    # Original imported local coordinates are centimetres with +Y up.
    basis = Matrix(((1,0,0,0),(0,0,-1,0),(0,1,0,0),(0,0,0,1)))
    require(np.allclose(np.array(trans)[:3,:],np.array(basis)[:3,:]*.01,atol=2e-8,rtol=0),trans)
    shaders=[x for x in mesh.materials[0].node_tree.nodes if x.type=='TEX_IMAGE' and x.image]
    dest=OUT/mode
    dest.mkdir()
    tex=dest/'Textures'
    tex.mkdir()
    maps={}
    bundled={}
    for node in shaders:
        img=node.image
        require(img.packed_file is not None, img.name)
        n=Path(img.filepath.removeprefix('//')).name
        blob=img.packed_file.data
        if mode=='Raw':
            require(n=='T_'+stem+'_BaseColor.png' and (INPUT/n).read_bytes()==blob,n)
        else:
            require(n in spec['channels'][mode].values(),n)
            with (tex/n).open('xb')as f:
                f.write(blob)
        img.filepath_raw='//Textures/'+n
        bundled[n]=dict(source='embedded',sha256=hashlib.sha256(blob).hexdigest(),size=list(img.size))
    require(len(bundled)==(1 if mode=='Raw' else 4),bundled)
    for channel,n in spec['channels'][mode].items():
        if mode=='Raw' or channel=='AO':
            with (tex/n).open('xb')as f:
                f.write((INPUT/n).read_bytes())
        path=tex/n
        maps[channel]=dict(file=path.relative_to(OUT).as_posix(),
                           sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                           colorspace='sRGB' if channel=='BaseColor' else 'linear',
                           flipGreen=mode=='Raw' and channel=='Normal')
    # Embed only the active shader references. Orphan image datablocks from legacy FBX are excluded.
    require(all(i.packed_file is not None for i in bpy.data.images if i.source=='FILE' and i.users),stem)
    authorMaterial=mesh.materials[0].name
    require(authorMaterial.startswith('M_'+stem+'_'),authorMaterial)
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    bpy.ops.wm.save_as_mainfile(filepath=str(dest/(stem+'_Editable.blend')),relative_remap=False,copy=True)
    # Bake only the rigid axis change, never an inferred centre, weld, remesh or rescale.
    mesh.transform(basis)
    obj.matrix_world=Matrix.Identity(4)
    bpy.context.scene.unit_settings.system='METRIC'
    bpy.context.scene.unit_settings.scale_length=.01
    bpy.context.view_layer.update()
    require('MatID_1' not in bpy.data.materials,'ambiguous slot')
    mesh.materials[0].name='MatID_1'
    mesh.materials[0].use_nodes=False
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    fbx=dest/(name+'.fbx')
    coords=np.empty((len(mesh.vertices),3),dtype='<f4')
    mesh.vertices.foreach_get('co',coords.ravel())
    indices=np.empty(len(mesh.loops),dtype='<i4')
    mesh.loops.foreach_get('vertex_index',indices)
    require(hashlib.sha256((coords*[1,-1,1]).astype('<f4').tobytes()).hexdigest()==layer['orderedVertices'],name+' coordinates')
    require(hashlib.sha256(indices.tobytes()).hexdigest()==layer['orderedCorners'],name+' topology')
    base_transform=export_fbx_bin.nors_transformed
    hits=[]
    def preserve_split_normals(*args,**kwargs):
        src=base_transform(*args,**kwargs)
        require(src.size==len(indices)*3,name+' normal count')
        require(hashlib.sha256(src.astype('<f4').tobytes()).hexdigest()==layer['derivedNormals'],name+' split normal fingerprint')
        result=src.astype(np.float64).reshape((-1,3))+delta[indices].astype(np.float64)/layer['unitsPerOne']
        hits.append(1)
        return result.reshape(src.shape).astype(src.dtype)
    # In-process only. Supply the pinned residual before FBX deduplication, never edit generated bytes.
    export_fbx_bin.nors_transformed=preserve_split_normals
    result=bpy.ops.export_scene.fbx(filepath=str(fbx), use_selection=True,object_types={'MESH'},
        axis_forward='-Y',axis_up='Z',use_mesh_modifiers=False, global_scale=1.,
        apply_unit_scale=True,apply_scale_options='FBX_SCALE_ALL',
        mesh_smooth_type='FACE',use_tspace=False,add_leaf_bones=False,bake_anim=False,path_mode='STRIP')
    export_fbx_bin.nors_transformed=base_transform
    require('FINISHED' in result and fbx.is_file() and hits==[1],name)
    stages[mode]=dict(name=name,file=fbx.relative_to(OUT).as_posix(),vertices=len(mesh.vertices),
                      triangles=len(mesh.polygons),textures=maps,packed=bundled,author_material=authorMaterial,
                      material_slot='MatID_1',material='M_'+stem,transform=trans,collision='NDOP26')
save(OUT/'reimport.json',dict(id=spec['id'],sources=stages,mesh_scale=1,centimetres=True,
     material_import=False,texture_import=False,reads=sorted(reads),version=bpy.app.version_string))
