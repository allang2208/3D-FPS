from pathlib import Path
import unreal as u
import json
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if project not in [Path("D:/FPS3D/FPSGAME").resolve(),Path("D:/FPS3D/FPSGAME/Work/HedgeMazeCamp/A37Stage").resolve()]:raise RuntimeError("Wrong project")
if u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world():raise RuntimeError("Preserve live PIE")
folder=Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA37")
folder.mkdir(exist_ok=True,parents=True)
catalog=json.loads((project/'Content/ColdSteelData/hedgemaze_catalog.json').read_text(encoding='utf-8-sig'))
data={}
for k in ['gate_pillar','vine_arch','vine_arch_ivy','lantern_bracket','lantern_studio','wall_clad_a','wall_core_320x960','wall_top_320','wall_end_160','rising_gate_grille']:
    sm=u.load_asset(catalog['meshes'][k])
    bounds=sm.get_bounding_box()
    data[k]=dict(name=sm.get_name(),lo=[bounds.min.x,bounds.min.y,bounds.min.z],hi=[bounds.max.x,bounds.max.y,bounds.max.z],mats=[slot.material_interface.get_path_name().split('.')[0] if slot.material_interface else '' for slot in sm.static_materials])
    if k=='lantern_studio' and not (folder/(sm.get_name()+'.fbx')).exists():
        options=u.FbxExportOption()
        options.set_editor_property("collision",False)
        options.set_editor_property("level_of_detail",False)
        task=u.AssetExportTask()
        task.object=sm;task.filename=str(folder/(sm.get_name()+'.fbx'))
        task.automated=True;task.options=options;task.prompt=False;task.selected=False
        task.exporter=u.StaticMeshExporterFBX()
        if not u.Exporter.run_asset_export_task(task):raise RuntimeError("Cannot extract lantern")
(folder/'bindings.json').write_text(json.dumps(data,indent=2),encoding="utf8")
print("HM37",data['lantern_studio'],data['wall_clad_a'])
