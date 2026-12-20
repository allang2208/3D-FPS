# Only the isolated NPC variants under WorkersR2 may be written.
import unreal as u, gc, json
from pathlib import Path
w=Path('D:/FPS3D/FPSGAME/Work/OutpostWorkers/Refit_20261220')
src=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/OutpostWorkers/Refit_20261220')
base='/Game/ForestPathStudy/VillageRegion/LumberMill/WorkersR2'
A=u.AssetToolsHelpers.get_asset_tools();E=u.EditorAssetLibrary;S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
G=u.GeometryScript_AssetUtils;Q=u.GeometryScript_MeshQueries;L=u.GeometryScript_List;B=u.GeometryScript_BoneWeights
refs=json.loads((Path('D:/FPS3D/FPSGAME/Work/OutpostWorkers/WorkFit_20261220')/'assets.json').read_text())
report={}
for j,key in enumerate(['Forearms']):
    d=json.loads((src/'ArmOnly.json').read_text())
    donor=u.load_asset(refs[d['source']])
    name='SK_WF2_'+key;path=base+'/'+name
    if any(t.get_path_name()==path for t in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()):raise RuntimeError('dirty asset')
    out=u.load_asset(path) if E.does_asset_exist(path) else A.duplicate_asset(name,base,donor)
    assert out and out!=donor and out.get_path_name()==path+'.'+name
    if S.get_lod_count(out)>1:
        if not S.remove_lods(out,list(range(S.get_lod_count(out)-1,0,-1))):raise RuntimeError('drop stale donor reductions')
    dm,ok=G.copy_mesh_from_skeletal_mesh(donor,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
    assert ok==u.GeometryScriptOutcomePins.SUCCESS
    assert dm.get_vertex_count()==len(d['verts'])
    u.GeometryScript_MeshEdits.set_all_mesh_vertex_positions(dm,L.convert_array_to_vector_list([u.Vector(*v) for v in d['verts']]))
    for i,weights in d['weights']:
        B.set_vertex_bone_weights(dm,i,[u.GeometryScriptBoneWeight(bone_index=idx,weight=float(s)) for idx,s in weights])
    opts=u.GeometryScriptCopyMeshToAssetOptions(enable_recompute_normals=False,enable_recompute_tangents=True,bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON)
    _,ok=G.copy_mesh_to_skeletal_mesh(dm,out,opts,u.GeometryScriptMeshWriteLOD(lod_index=0))
    assert ok==u.GeometryScriptOutcomePins.SUCCESS
    if not S.regenerate_lod(out,3,True,False):raise RuntimeError('LOD generation failed')
    maps=[[S.get_lod_material_slot(out,l,i) for i in range(S.get_num_sections(out,l))] for l in range(3)]
    assert [x.material_interface for x in donor.materials]==[x.material_interface for x in out.materials]
    assert maps[0][:4]==[0,1,2,3]
    assert out.skeleton==donor.skeleton and S.get_lod_count(out)==3
    assert E.save_loaded_asset(out,False)
    u.log('WORKFIT '+key+' saved '+str(maps))
    report[d['source']]=dict(path=out.get_path_name(),maps=maps)
    (w/'arm_saved.json').write_text(json.dumps(report,indent=2))
    del dm,d;gc.collect()
