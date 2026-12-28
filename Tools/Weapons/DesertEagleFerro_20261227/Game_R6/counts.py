import os,json,unreal as u,collections
from pathlib import Path
here=Path(__file__).resolve().parent
out=Path(os.getenv('FPS_ART_DATA','F:/FPSGAMEData'))/'ArtProduction/SourceAssets/Weapons'/here.parent.name/here.name
sub=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
root='/Game/Weapons/DesertEagle/FerroMKIV_20261228/'
def read(sk):
    detail=[]
    for level in range(sub.get_lod_count(sk)):
        dm,status=u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(sk,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=level))
        if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Cannot read LOD')
        _,ids,_=u.GeometryScript_Materials.get_all_triangle_material_i_ds(dm)
        ids=collections.Counter(u.GeometryScript_List.convert_index_list_to_array(ids))
        detail.append(dict(tri=dm.get_triangle_count(),vertices=sub.get_num_verts(sk,level),by_slot=dict(sorted(ids.items()))))
        del dm
    return dict(lods=detail,materials=[[str(m.material_slot_name),m.material_interface.get_path_name()] for m in sk.materials],skeleton=sk.skeleton.get_path_name(),morphs=sorted(str(x) for x in sk.get_all_morph_target_names()),policy=sk.get_editor_property("lod_settings").get_path_name())
if __name__=="__main__":
    # Fail before opening assets on an unqueued launch. The outer runner owns the wait.
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'Build'))
    from ue_python_queue import require_ue_ticket
    require_ue_ticket(__file__, writes=False)
    result={}
    for name in ['SK_DE50_Ferro_Manny','SK_Dual_DE50_Ferro_l','SK_Dual_DE50_Ferro_r']:
        result[name]=read(u.load_asset(root+name))
        u.log('FERRO_LOD '+name+' '+str(result[name]['lods']))
    for name in ['SM_DE50_RedSpine_Stock','SM_DE50_RedSpine_Pyre','SM_Ferro_ExtMag']:
        mesh=u.load_asset(root+name)
        result[name]=[int(mesh.get_num_triangles(i)) for i in range(mesh.get_num_lods())]
    (out/(os.environ['FERRO_LOG']+'.json')).write_text(json.dumps(result,indent=1),encoding='utf8')
    if os.environ['FERRO_LOG']=='after':
        comparisons={}
        for name in ['/Game/Weapons/DesertEagle/R13/Single/SK_DE50_Manny',
                     '/Game/Weapons/DesertEagle/SovereignPyre_20261227/SK_DE50_SovereignPyre_Manny']:
            mesh=u.load_asset(name)
            if mesh:
                dm,status=u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(mesh,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=0))
                if status==u.GeometryScriptOutcomePins.SUCCESS:
                    _,ids,_=u.GeometryScript_Materials.get_all_triangle_material_i_ds(dm)
                    sections=collections.Counter(u.GeometryScript_List.convert_index_list_to_array(ids))
                    comparisons[name]=dict(total=dm.get_triangle_count(),sections={str(m.material_slot_name):sections[i] for i,m in enumerate(mesh.materials)})
        (out/'reference.json').write_text(json.dumps(comparisons,indent=1),encoding='utf8')
