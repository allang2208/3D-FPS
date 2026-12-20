# Run inside FishingCabin/FisherCuff_20261220/Stage with UE 5.8 -run=pythonscript.
import unreal as u,math,os,json
from pathlib import Path
w=Path(__file__).resolve().parent
stage=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
assert stage.name=='Stage' and stage.parent.name=='FisherCuff_20261220'
src=Path(os.getenv('FPSGAME_SOURCE_ASSETS','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'WorldGeneration/FishingCabin'/stage.parent.name
d=json.loads((src/'tailoring.json').read_text())
dst='/Game/ForestPathStudy/VillageRegion/FishingCabin/Fisher'
assert (stage/'Content'/dst[6:]).resolve().is_relative_to((stage/'Content').resolve())
E=u.EditorAssetLibrary;A=u.AssetToolsHelpers.get_asset_tools();L=u.MaterialEditingLibrary
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
E.make_directory(dst)
def save(obj):
 assert obj and obj.get_path_name().startswith(dst+'/')
 if not E.save_loaded_asset(obj,False):raise RuntimeError('Cannot save '+str(obj))
 u.log('FISHLOOK saved '+obj.get_name())
def get(n):return u.load_asset(dst+'/'+n) if E.does_asset_exist(dst+'/'+n) else None
donor=u.load_asset('/Game/ForestPathStudy/VillageRegion/LumberMill/WorkersR2/SK_WF2_Smith')
B=u.GeometryScript_BoneWeights;G=u.GeometryScript_AssetUtils;Q=u.GeometryScript_MeshQueries
slots=d['slots']
mats=[x.material_interface for x in get('SK_FC_Fisher').materials]
def make(riding):
 name='SK_FC_FisherTravel' if riding else 'SK_FC_Fisher'
 out=get(name) or A.duplicate_asset(name,dst,donor)
 if not out or out==donor:raise RuntimeError('Private copy required')
 if S.get_lod_count(out)>1:S.remove_lods(out,list(range(S.get_lod_count(out)-1,0,-1)))
 dm,ok=G.copy_mesh_from_skeletal_mesh(donor,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
 assert ok==u.GeometryScriptOutcomePins.SUCCESS
 base=dm.get_vertex_count();nf=dm.get_triangle_count()
 if base!=len(d['positions']):raise RuntimeError('Pattern no longer matches workwear')
 u.GeometryScript_MeshEdits.set_all_mesh_vertex_positions(dm,u.GeometryScript_List.convert_array_to_vector_list([u.Vector(*p) for p in d['folded' if riding else 'positions']]))
 buf=u.GeometryScriptSimpleMeshBuffers(vertices=[u.Vector(*p) for p in d['vertices']],normals=[u.Vector(*n) for n in d['normals']],uv0=[u.Vector2D(*x) for x in d['uv0']],triangles=[u.IntVector(*t) for t in d['faces']])
 u.GeometryScript_MeshEdits.append_buffers_to_mesh(dm,buf,8,True)
 if dm.get_vertex_count()!=base+len(d['vertices']):raise RuntimeError('Noncompact geometry')
 for i,weights in d['cuff_weights'].items():
  B.set_vertex_bone_weights(dm,int(i),[u.GeometryScriptBoneWeight(bone_index=k,weight=float(t)) for k,t in weights])
 for j,weights in enumerate(d['weights']):
  B.set_vertex_bone_weights(dm,base+j,[u.GeometryScriptBoneWeight(bone_index=idx,weight=float(val)) for idx,val in weights])
 for j in range(nf,dm.get_triangle_count()):u.GeometryScript_Materials.set_triangle_material_id(dm,j,0 if j>=nf+d['cuff_start'] else 8,True)
 remove=list(d['remove'])
 if riding:
    lo,hi=d['carry_range']
    remove.extend(range(nf+lo,nf+hi))
    _,bones=B.get_all_bones_info(dm)
    names={str(b.name):b.index for b in bones}
    for j,(v,v2) in enumerate(zip(d['positions'],d['folded'])):
        if v!=v2:B.set_vertex_bone_weights(dm,j,[u.GeometryScriptBoneWeight(bone_index=names['pelvis'],weight=1.)])
 u.GeometryScript_MeshEdits.delete_triangles_from_mesh(dm,u.GeometryScript_List.convert_array_to_index_list(remove),True)
 opts=u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,new_materials=mats,new_material_slot_names=slots,
  enable_recompute_normals=False,enable_recompute_tangents=True,bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON)
 _,ok=G.copy_mesh_to_skeletal_mesh(dm,out,opts,u.GeometryScriptMeshWriteLOD(lod_index=0))
 if ok!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Skeletal write')
 if not S.regenerate_lod(out,3,True,False):raise RuntimeError('Could not generate LODs')
 save(out)
 (w/(name+'.json')).write_text(json.dumps(dict(mesh=out.get_path_name(),source=donor.get_path_name(),lods=S.get_lod_count(out),materials=[x.get_path_name() for x in mats],pattern=base,tackle=len(d['vertices'])),indent=2))
make(False)
make(True)
