"""Recoverable inventory of the saved branch, including actual LOD render payload and active skin parameters."""
from pathlib import Path
import json,sys,os,hashlib
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'Tools/Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__,writes=False)
import unreal as u
W=ROOT/'Work/MinerDetailR1_20270101'
W.mkdir(parents=True,exist_ok=True)
D=json.loads((HERE/'donors.json').read_bytes())
LIB=u.MaterialEditingLibrary
def name(o):return o.get_path_name() if o else ''
def prop(o,p,default=None):
    try:return o.get_editor_property(p)
    except Exception:return default
def load(p):
    o=u.load_asset(p)
    if not o:raise RuntimeError('Missing '+p)
    return o
def save_json(f,doc):
    (W/f).write_text(json.dumps(doc,ensure_ascii=False,indent=1),encoding='utf8')

import re
u.AssetRegistryHelpers.get_asset_registry().wait_for_completion()
u.load_module('StaticMeshEditor')
SM=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
# A fresh build has a local receipt. A cold read after closeout uses the archived release.
published = W / 'published.json'
if not published.exists():
    published = (ROOT / 'Content').resolve().parent / 'ArtProduction/SulfurMine/MinerDetailR1_20270101/published.json'
pub = json.loads(published.read_bytes())
r={'batch':os.environ['FPSGAME_QUEUE_BATCH'],'assets':{},'donors':{}}
def require(val,why):
    if not val:raise RuntimeError(why)
def mesh_tris(obj,i):
    dm,status=u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(obj,u.DynamicMesh(),
        u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False,request_tangents=False),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=i))
    return dm.get_triangle_count()
for path,h in pub['saved'].items():
    p=ROOT/(path.replace('/Game/','Content/')+'.uasset')
    require(hashlib.sha256(p.read_bytes()).hexdigest()==h,'Saved package changed '+str(p))
    obj=load(path)
    label=obj.get_name()
    row=r['assets'][label]=dict(asset=path,sha=h)
    if isinstance(obj,u.Texture2D):
        k=label.removesuffix('_Mine')
        row.update(native=[obj.blueprint_get_size_x(),obj.blueprint_get_size_y()],comp=str(obj.compression_settings),srgb=obj.srgb,
           cap=prop(obj,'max_texture_size'),group=str(obj.lod_group),mips=str(obj.mip_gen_settings),bias=prop(obj,'lod_bias'),pinned=obj.never_stream)
        require(max(row['native'])<=pub['textures'][k]['target'] and not row['pinned'],label)
    elif isinstance(obj,u.MaterialInstanceConstant):
        overrides=pub['materials'][label]['override']
        row['params']={k:name(LIB.get_material_instance_texture_parameter_value(obj,k)) for k in overrides}
        require(row['params']==overrides,label+' skin')
    elif isinstance(obj,u.StaticMesh):
        box=obj.get_bounds()
        row.update(tris=[obj.get_num_triangles(i) for i in range(SM.get_lod_count(obj))],
                   verts=[SM.get_number_verts(obj,i) for i in range(SM.get_lod_count(obj))],
                   slots=[name(s.material_interface) for s in obj.static_materials],
                   half=[box.box_extent.x,box.box_extent.y,box.box_extent.z],simple=SM.get_simple_collision_count(obj),
                   convex=SM.get_convex_collision_count(obj),screens=list(SM.get_lod_screen_sizes(obj)))
    elif isinstance(obj,u.SkeletalMesh):
        row.update(tris=[mesh_tris(obj,i) for i in range(S.get_lod_count(obj))],
                   verts=[S.get_num_verts(obj,i) for i in range(S.get_lod_count(obj))],skeleton=name(obj.skeleton),
                   slots=[(str(a.material_slot_name),name(a.material_interface)) for a in obj.materials])
        if 'Forearms' in label:
            require([s[1] for s in row['slots']]==pub['body']['mats'],'Body material drift')
    if 'tris' in row and 'Forearms' not in label:
        stats=next(x for x in pub['mesh'].values() if x['package']==path)
        require(stats['render']==row['tris'],label+' topology changed')
    save_json('saved-branch.json',r)
for p,h in json.loads((HERE/'source_hashes.json').read_bytes()).items():
    r['donors'][p]=hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h
require(all(r['donors'].values()),'Donor changed')
r['complete']=True
save_json('saved-branch.json',r)
u.log('MINER_DETAIL saved packages '+str(len(r['assets'])))
