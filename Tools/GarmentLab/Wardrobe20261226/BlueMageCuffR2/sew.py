"""Derive only the active blue weapon sleeves. Preserve the Wardrobe R1 assets in place."""
import gzip, json, hashlib, os, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
P=HERE.parents[3]
sys.path[:0]=[str(P/'Tools/Build'),str(HERE)]
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__)
import unreal as u
from tailor import fitted
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=P:
    raise RuntimeError('Expected FPSGAME')
PROD=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
SOURCE=PROD/'SourceAssets/Characters/Wardrobe20261226/SleeveR1/Retopo/blue_mage'
OUT=PROD/'Wardrobe20261226/BlueMageCuffR2'
OUT.mkdir(parents=True,exist_ok=True)
ROOT='/Game/Characters/ModularOutfit20260924/Wardrobe20261226/'
DEST=ROOT+'BlueMageCuffR2/Sleeves'
BASE=ROOT+'SleeveR1/Sleeves/blue_mage/'
E=u.EditorAssetLibrary
G=u.GeometryScript_AssetUtils
B=u.GeometryScript_BoneWeights
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
A=u.AssetToolsHelpers.get_asset_tools()

def mesh_path(ref):
    return P/'Content'/(ref.split('.')[0].removeprefix('/Game/')+'.uasset')

def load(ref):
    a=u.load_asset(ref)
    if not a:raise RuntimeError(ref)
    return a

def add_shell(dm,d,slot):
    _,bones=B.get_all_bones_info(dm)
    indices={str(v.name):v.index for v in bones}
    start,first=dm.get_vertex_count(),dm.get_triangle_count()
    buf=u.GeometryScriptSimpleMeshBuffers(vertices=[u.Vector(*v) for v in d['positions']],
        normals=[u.Vector(*v) for v in d['normals']],uv0=[u.Vector2D(*v) for v in d['uv']],
        triangles=[u.IntVector(*v) for v in d['triangles']])
    u.GeometryScript_MeshEdits.append_buffers_to_mesh(dm,buf,0,True)
    if start+len(d['positions'])!=dm.get_vertex_count():raise RuntimeError('Lining append failed')
    for i,row in enumerate(d['weights']):
        _,ok=B.set_vertex_bone_weights(dm,start+i,[u.GeometryScriptBoneWeight(bone_index=indices[k],weight=w) for k,w in row])
        if not ok:raise RuntimeError('Cannot bind underlayer')
    for i in range(len(d['triangles'])):
        u.GeometryScript_Materials.set_triangle_material_id(dm,first+i,slot,True)

def make(rig,ref,*,source_dir=SOURCE,folder=DEST,prefix='SK_CuffR2_',turnbacks=None):
    raw=(source_dir/(rig+'.json.gz')).read_bytes()
    d=json.loads(gzip.decompress(raw))
    source=d['source']
    if hashlib.sha256(mesh_path(source).read_bytes()).hexdigest()!=d['digest']:
        raise RuntimeError('Sleeve donor changed '+source)
    limits=fitted(d,turnbacks)
    base=load(ref)
    slots=list(base.get_editor_property('materials'))
    mats=[x.material_interface for x in slots]
    names=[str(x.material_slot_name) for x in slots]
    if names[-1]!='Sewn_Twill' or not all(mats):raise RuntimeError('Sleeve topology changed '+ref)
    name=prefix+rig
    dest=folder+'/'+name
    old=load(dest) if E.does_asset_exist(dest) else None
    if old and E.get_metadata_tag(old,'BlueSleeveParent')!=ref:raise RuntimeError('Foreign asset '+dest)
    donor=load(source)
    dm,result=G.copy_mesh_from_skeletal_mesh(donor,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
    if result!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Cannot read '+source)
    add_shell(dm,d,len(mats)-1)
    opts=u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,new_materials=mats,new_material_slot_names=names,
        enable_recompute_normals=False,enable_recompute_tangents=True,
        bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON)
    obj=old or A.duplicate_asset(name,folder,base)
    if not obj:raise RuntimeError(dest)
    obj.modify()
    E.set_metadata_tag(obj,'BlueSleeveParent',ref)
    _,status=G.copy_mesh_to_skeletal_mesh(dm,obj,opts,u.GeometryScriptMeshWriteLOD(lod_index=0))
    if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Write '+dest)
    if not S.regenerate_lod(obj,3,True,False):raise RuntimeError('LOD '+dest)
    if not E.save_loaded_asset(obj,False):raise RuntimeError('Save '+dest)
    u.log('BLUE_R2_SEWN '+rig+' '+obj.get_path_name())
    return dict(source=source,parent=ref,saved=obj.get_path_name(),layers=names,turnback=limits)

if __name__=='__main__':
    cfg=json.loads((P/'Content/ColdSteelData/modular_outfits.json').read_bytes())
    active={}
    for body in [cfg,*cfg.get('body_variants',{}).values()]:
        for rig,ref in body.get('items',{}).get('ue_blue_mage_robe',{}).get('rig_meshes',{}).items():
            if rig=='Body' or not ref.startswith(BASE):continue
            if ref!=BASE+'SK_WL_blue_mage_'+rig+'.SK_WL_blue_mage_'+rig:raise RuntimeError(ref)
            active[rig]=ref
    records={}
    for key in sorted(active,key=lambda k:(k not in ('M4','RuneSword','Super90'),k)):
        records[key]=make(key,active[key])
        (OUT/'sewn.json').write_text(json.dumps(records,indent=2),encoding='utf8')
    u.log('BLUE_R2_SEWN_COMPLETE '+str(len(records)))
