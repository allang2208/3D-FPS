from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA22"
src=source/"PlanA22"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA22")
garden=hm+"/PlanA22"
(batch/"Before").mkdir(exist_ok=True,parents=True)
src.mkdir(exist_ok=True,parents=True)
old=hm+"/PlanA21"

if (batch/"graphs21.json").exists(): raise RuntimeError("Preserved inputs already exist")
graphs={}
for key,short in {
 "Paving":"M_HM_V6_FlagstoneRelief","Yew":"M_HM_V7_BoxwoodMantle","Ashlar":"M_HM_V8_GothicStoneV32",
 "Lancet":"M_HM_V8_PillarLancetV32","OldIvy":"M_HM_V10_GothicHangingIvy","OldBark":"M_HM_V11_NaturalVineBark"}.items():
    m=must(hm+"/Materials/"+short)
    c=custom(m)
    graphs[key]=dict(path=hm+"/Materials/"+short,code=c.get_editor_property('code'),inputs=[str(x.get_editor_property('input_name')) for x in c.get_editor_property('inputs')])
    print("HM22",key,graphs[key]["inputs"])
files=["Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp","Source/FPSGAME/Dungeons/HedgeMazeGardenArt.h","Source/FPSGAME/FPSUDSHillsAtmosphere.cpp","Content/GameMaps/Design/L_HedgeMaze_Subject.umap","Content/ColdSteelData/hedgemaze_catalog.json"]
files+=["Content/"+v["path"][6:]+".uasset" for v in graphs.values()]
for rel in files:
    p=batch/"Before"/rel
    p.parent.mkdir(exist_ok=True,parents=True)
    if not p.exists():shutil.copy2(root/rel,p)
receipt("graphs21",graphs)
catalog=json.loads((root/"Content/ColdSteelData/hedgemaze_catalog.json").read_text(encoding="utf-8-sig"))
for path in [catalog["meshes"][k] for k in ["gate_pillar","pilaster_960","vine_arch","vine_arch_ivy"]]+[hm+"/MeshesV11/SM_HM_V11_BotanicalVineArch_Ivy",hm+"/MeshesV7/SM_HM_V7_HedgePanel_320x320_A",hm+"/MeshesV7/SM_HM_V7_HedgeTop_320"]:
    sm=must(path)
    print(sm.get_name(), [s.material_interface.get_name() for s in sm.get_editor_property("static_materials")])
world=u.EditorLoadingAndSavingUtils.load_map("/Game/GameMaps/Design/L_HedgeMaze_Subject")
counts={}
for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
    for c in a.get_components_by_class(u.StaticMeshComponent):
        if c.static_mesh and ('/Dungeons/HedgeMaze/' in c.static_mesh.get_path_name()):
            k=c.static_mesh.get_name()
            counts[k]=counts.get(k,0)+1
receipt("map_inputs",counts)
print("V21 backups stored",len(files), "map inputs",len(counts))
