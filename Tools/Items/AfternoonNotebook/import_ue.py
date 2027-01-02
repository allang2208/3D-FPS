"""R1 closed notebook only. Queue this file with Invoke-UEPython.ps1.
The folio's pinned importer and historical receipt remain unchanged.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import sys
import unreal as u

project = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(project / "Tools/Build"))
sys.path.insert(0, str(project / "Tools/AssetHygiene/SourceConsolidation/PackBookCloseout"))
from packbook_guard import protect_group
import ue_python_queue

ue_python_queue.require_ue_ticket(__file__, writes=True)
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve() != project:
    raise RuntimeError("Unexpected project for notebook import")
ticket = os.environ["FPSGAME_QUEUE_BATCH"]
version = "20261226-R1"
source = project / "SourceAssets/AfternoonNotebook" / version
batch = Path("F:/FPSGAMEData/ArtProduction/AfternoonNotebook") / version
receipt = batch / f"import-{ticket}.json"
new = "/Game/Items/AfternoonNotebook"
slot = new + "/SM_AfternoonNotebook"
materials = {name: new + "/M_EquipmentDraft_" + name for name in ("Plate", "Binding")}
textures = {name: new + "/T_EquipmentDraft_" + name for name in ("BC", "N", "ORM", "Cover")}
owner = "FPSAfternoonNotebookBatch"
expected = {slot: u.StaticMesh, **{p: u.Material for p in materials.values()},
            **{p: u.Texture2D for p in textures.values()}}
E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
u.load_module("StaticMeshEditor")
S = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
pending = {}

# Protect against mixed exports, partial output folders and changed edition labels.
INPUTS = {
    "geometry.json": "8d6cfc6450ca102495e73c2134aebf5141c9e0bc580dd1fec07c6548015c1e21",
    "Artwork/Cover.png": "1f4cf8fb376be607a627e2c280f4bdb758e878daf96b308607e680850eafb98f",
    "Textures/T_EquipmentDraft_BC.png": "400b198911318d66a69421d8779b1844d9cd55253920b34755bd24f8347f2caf",
    "Textures/T_EquipmentDraft_N.png": "beffec9c5bca1076924f557ed9c2cf43a118805a88111aad6941122ed43b6a48",
    "Textures/T_EquipmentDraft_ORM.png": "381fc75b35da4c23d0d09dbe27acf36943a60da419e84091238b5d7009629f9a",
    "FBX/SM_AfternoonNotebook.fbx": "896afe2022d283bedf798d58f37ad5c09ad1338be466f34f3c2fae37b967b339",
    "FBX/SM_AfternoonNotebook_LOD1.fbx": "c96e7cf566cbec0bc6a1e2776b700e1d701b9a581e362500c214be43f1304690",
    "FBX/SM_AfternoonNotebook_LOD2.fbx": "94a3374b9055c35f9b199fc65861d39a337223dbec56ff071c6780d2ab58085b",
}


def preflight():
    if receipt.exists():
        raise FileExistsError(receipt)
    for relative, digest in INPUTS.items():
        file = source / relative
        if file.resolve() != file or sha256(file.read_bytes()).hexdigest() != digest:
            raise ValueError(f"R1 input changed: {relative}")
    if not S or any(not hasattr(S, method) for method in (
            "import_lod", "get_lod_count", "get_simple_collision_count",
            "remove_collisions", "add_simple_collisions")) or not hasattr(E, "save_loaded_assets"):
        raise RuntimeError("Notebook LOD, collision and batch save support required")
    return json.loads((source / "geometry.json").read_bytes())


def disk_state():
    root = (project / "Content").resolve()
    result = {}
    for pkg in expected:
        file = root / (pkg[6:] + ".uasset")
        if file.resolve() != file:
            raise RuntimeError("Redirected book package: " + pkg)
        if os.path.lexists(file):
            info = file.stat()
            if info.st_nlink != 1 or info.st_file_attributes & stat.FILE_ATTRIBUTE_READONLY:
                raise RuntimeError("Read-only or shared package: " + pkg)
            result[pkg] = sha256(file.read_bytes()).hexdigest()
    return result


def check_ownership(existing):
    dirty = {p.get_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
    for path, cls in expected.items():
        if path in dirty or E.does_asset_exist(path) != (path in existing):
            raise RuntimeError("Unsaved package or registry mismatch: " + path)
        if path in existing:
            obj = E.load_asset(path)
            if (not isinstance(obj, cls) or obj.get_path_name().split(".")[0] != path
                    or E.get_metadata_tag(obj, owner) != version):
                raise RuntimeError("Another author owns " + path)


def stage(obj):
    name = obj.get_path_name().split(".")[0]
    if name in pending or name not in expected or not isinstance(obj, expected[name]):
        raise RuntimeError("Unexpected import target: " + name)
    E.set_metadata_tag(obj, owner, version)
    pending[name] = obj


def ingest(path,filename,opts=None):
    task=u.AssetImportTask()
    task.filename=str(filename)
    task.destination_path,task.destination_name=path.rsplit('/',1)
    task.automated=True
    task.save=False
    task.replace_existing=E.does_asset_exist(path)
    task.replace_existing_settings=True
    if opts is not None:
        task.factory=u.FbxFactory()
        task.options=opts
    A.import_asset_tasks([task])
    if [str(p).split(".")[0] for p in task.imported_object_paths] != [path]:
        raise RuntimeError('Importer returned no object for '+str(filename))
    obj=E.load_asset(path)
    if not isinstance(obj, expected[path]):
        raise RuntimeError('Missing import target '+path)
    return obj


def load_maps():
    out={}
    for ch,path in textures.items():
        source_file=source/'Artwork/Cover.png' if ch=='Cover' else source/'Textures'/(path.rsplit('/',1)[1]+'.png')
        tex=ingest(path,source_file)
        comp={'BC':'TC_DEFAULT','Cover':'TC_DEFAULT','N':'TC_NORMALMAP','ORM':'TC_MASKS'}[ch]
        tex.set_editor_property('compression_settings',getattr(u.TextureCompressionSettings,comp))
        tex.set_editor_property('compression_no_alpha',True)
        tex.set_editor_property('srgb',ch in ('BC','Cover'))
        tex.set_editor_property('flip_green_channel',ch=='N')
        if ch=='Cover':
            tex.set_editor_property('power_of_two_mode',u.TexturePowerOfTwoSetting.STRETCH_TO_POWER_OF_TWO)
        tex.set_editor_property('never_stream',False)
        tex.set_editor_property('max_texture_size',2048)
        stage(tex)
        out[ch]=tex
    return out

def make_mat(name,maps):
    path=materials[name]
    mat=E.load_asset(path) if E.does_asset_exist(path) else A.create_asset(
        path.rsplit('/',1)[1],new,u.Material,u.MaterialFactoryNew())
    for expression in list(L.get_material_expressions(mat)):
        L.delete_material_expression(mat,expression)
    mat.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property('two_sided',False)
    mat.set_editor_property('used_with_instanced_static_meshes',True)
    def generic(k,xx,yy,**properties):
        n=L.create_material_expression(mat,getattr(u,'MaterialExpression'+k),xx,yy)
        for attr,val in properties.items():
            n.set_editor_property(attr,val)
        return n
    def sample(k,kind,y):
        return generic('TextureSample',-454,y,texture=maps[k],sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+kind))
    def prop(n,channel,p):
        if not L.connect_material_property(n,channel,getattr(u.MaterialProperty,'MP_'+p)):
            raise RuntimeError('Cannot bind '+p)
    plate=name=='Plate'
    prop(sample('Cover' if plate else 'BC','COLOR',-300),'RGB','BASE_COLOR')
    prop(generic('Constant',-198,-72,r=.205 if plate else .33),'','SPECULAR')
    normal=sample('N','NORMAL',241)
    if plate:
        prop(generic('Constant',-249,63,r=.60),'','ROUGHNESS')
        coord=generic('TextureCoordinate',-741,264,u_tiling=.33,v_tiling=.46)
        if not L.connect_material_expressions(coord,'',normal,'UVs'):
            raise RuntimeError('Cannot bind plate paper UVs')
    else:
        orm=sample('ORM','MASKS',-26)
        for ch,p in [('R','AMBIENT_OCCLUSION'),('G','ROUGHNESS'),('B','METALLIC')]:
            prop(orm,ch,p)
    prop(normal,'RGB','NORMAL')
    L.recompile_material(mat)
    stage(mat)
    return mat

def create_item_mesh(mat):
    opts=u.FbxImportUI()
    opts.automated_import_should_detect_type=False
    opts.import_mesh=True
    opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal=False
    opts.import_animations=False
    opts.import_materials=False
    opts.import_textures=False
    data=opts.static_mesh_import_data
    data.combine_meshes=True
    data.auto_generate_collision=False
    data.generate_lightmap_u_vs=False
    data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    lods=geometry['lods']
    mesh=ingest(slot,source/lods[0]['file'],opts)
    for idx,level in enumerate(lods[1:],1):
        if S.import_lod(mesh,idx,str(source/level['file']))!=idx:
            raise RuntimeError('Import failed for '+level['file'])
    ns=mesh.get_editor_property('nanite_settings').copy()
    ns.enabled=False
    mesh.set_editor_property('nanite_settings',ns)
    labels=set()
    for index,section in enumerate(mesh.static_materials):
        label=str(section.get_editor_property('material_slot_name')).lower()
        if label not in ('plate','binding'):
            raise RuntimeError("Unexpected material slot: " + label)
        labels.add(label)
        mesh.set_material(index,mat[label.capitalize()])
    if labels != {'plate','binding'}:
        raise RuntimeError("Both R1 materials are required")
    S.remove_collisions(mesh)
    shape=getattr(u,'ScriptCollisionShapeType',None) or u.ScriptingCollisionShapeType
    if S.add_simple_collisions(mesh,shape.BOX)<0:
        raise RuntimeError('Simple book collision unavailable')
    counts = [int(mesh.get_num_triangles(i)) for i in range(S.get_lod_count(mesh))]
    if (counts != [row['triangles'] for row in lods] or S.get_simple_collision_count(mesh) < 1
            or mesh.get_editor_property('nanite_settings').enabled):
        raise RuntimeError("Mesh LOD, collision or Nanite mismatch")
    stage(mesh)
    return mesh


geometry = preflight()
before = disk_state()
check_ownership(before)
recovery = protect_group((project / "Content").resolve() / new[6:],
                         {p.rsplit("/",1)[-1]:before.get(p) for p in expected},
                         batch / ("before-" + ticket), ticket)
if before != disk_state():
    raise RuntimeError("Notebook packages changed during backup")
check_ownership(before)
if not E.does_directory_exist(new) and not E.make_directory(new):
    raise RuntimeError("Missing notebook asset directory")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
maps = load_maps()
create_item_mesh({k: make_mat(k, maps) for k in materials})

if pending.keys() != expected.keys() or preflight() != geometry or disk_state() != before:
    raise RuntimeError("Incomplete notebook build or input drift. Nothing requested for save.")
ue_python_queue.require_ue_ticket(__file__, writes=True)
# UE may still fail partway through disk I/O. Preserve the exact pre-save
# state and intended members for ticket-based recovery. Never auto-retry.
record = dict(geometry=geometry, packages=[o.get_path_name() for o in pending.values()],
              source_sha256=INPUTS, before_sha256=before, recovery=recovery, ticket=ticket, tested=False)
with receipt.with_suffix(".prepared.json").open("x", encoding="utf8") as f:
    json.dump(record, f, indent=2)
if not E.save_loaded_assets(list(pending.values()), False):
    raise RuntimeError(f"Inspect the seven packages for {ticket} before further writes")
after = disk_state()
if (after.keys() != expected.keys() or any(p.get_name() in expected for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages())):
    raise RuntimeError(f"Incomplete disk save for {ticket}")
with receipt.open("x", encoding="utf8") as f:
    json.dump(dict(record, after_sha256=after), f, indent=2)
u.log("AFTERNOON_NOTEBOOK_COMPLETE " + str(receipt))
