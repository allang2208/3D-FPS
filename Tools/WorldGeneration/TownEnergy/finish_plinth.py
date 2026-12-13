"""Finish the inlaid platform in UE's native handedness, retaining sections and body."""
from pathlib import Path
import os
import json
import unreal as u


def apply(mesh):
    a=u.GeometryScript_AssetUtils
    options=u.GeometryScriptCopyMeshFromAssetOptions()
    options.set_editor_property('apply_build_settings',False)
    options.set_editor_property('request_tangents',False)
    dm,result=a.copy_mesh_from_static_mesh(mesh,u.DynamicMesh(),options,u.GeometryScriptMeshReadLOD())
    if result!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Plinth source unavailable')
    # The surface stream uses the first UV set. No tangent is averaged across
    # a bevel and the inset next to it, or across the wear metadata in UV1.
    opts=u.GeometryScriptTangentsOptions(type=u.GeometryScriptTangentTypes.PER_TRIANGLE,uv_layer=0)
    u.GeometryScript_Normals.compute_tangents(dm,opts)
    write=u.GeometryScriptCopyMeshToAssetOptions(replace_materials=False,enable_recompute_normals=False,
        enable_recompute_tangents=False,enable_remove_degenerates=True)
    _,result=a.copy_mesh_to_static_mesh(dm,mesh,write,u.GeometryScriptMeshWriteLOD(lod_index=0))
    if result!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Cannot commit dressed stone')
    u.EditorAssetLibrary.set_metadata_tag(mesh,'TangentBasis','UV0.PerTriangle.AmberR4')
    ns=mesh.get_editor_property('nanite_settings')
    if ns.get_editor_property('enabled') and hasattr(u,'PlazaInstanceTools'):
        if not u.PlazaInstanceTools.build_nanite_data(mesh):raise RuntimeError('Plinth Nanite rebuild failed')


def main():
    path='/Game/WorldGeneration/HillsNightRaid/TownEnergy/AmberR4/SM_TE_Plinth'
    mesh=u.load_asset(path)
    if not mesh or str(u.EditorAssetLibrary.get_metadata_tag(mesh,'AuthoringSource'))!='TownEnergyAmberR4':
        raise RuntimeError('Unknown plinth')
    apply(mesh)
    if hasattr(u,'AssetCompilingManager'):u.AssetCompilingManager.get().finish_all_compilation()
    if not u.EditorAssetLibrary.save_loaded_asset(mesh,False):raise RuntimeError(path)
    (Path(os.environ['TOWN_BATCH'])/'imported.json').write_text(json.dumps(dict(
        saved=[mesh.get_path_name()],basis='UV0 native per-triangle',lod=0),indent=2),encoding='utf8')


if __name__=='__main__':main()
