from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA21"
src=source/"PlanA21"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA21")
garden=hm+"/PlanA21"
(batch/"Before").mkdir(exist_ok=True,parents=True)
src.mkdir(exist_ok=True,parents=True)
old=hm+"/PlanA20"

# Read live V20 packages before extending their graphs. Never overwrite a previous snapshot.
if (batch/"graphs20.json").exists(): raise RuntimeError("This batch already has an input snapshot")
graphs={}
for key in ["Paving","Yew","Ashlar","Litter","Hedera","Soil"]:
    path={"Hedera":old+"/Materials/M_HM_A20_Hedera","Soil":hm+"/Materials/M_HM_V18_GardenBedSoil"}.get(key,path_for(key))
    node=custom(must(path))
    graphs[key]=dict(path=path,code=node.get_editor_property('code'),inputs=[str(x.get_editor_property('input_name')) for x in node.get_editor_property('inputs')])
files=["Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp","Source/FPSGAME/Dungeons/HedgeMazeGardenArt.h","Source/FPSGAME/FPSUDSHillsAtmosphere.cpp","Content/GameMaps/Design/L_HedgeMaze_Subject.umap","Content/ColdSteelData/hedgemaze_catalog.json"]
files+=["Content/"+v["path"][6:]+".uasset" for v in graphs.values()]
for rel in files:
    p=batch/"Before"/rel
    p.parent.mkdir(exist_ok=True,parents=True)
    if not p.exists():shutil.copy2(root/rel,p)
receipt("graphs20",graphs)
print("HM21 backup",len(files),list(graphs))
sky=u.get_default_object(u.load_class(None,"/Game/UltraDynamicSky/Blueprints/Ultra_Dynamic_Sky.Ultra_Dynamic_Sky_C"))
for k in ["Sky Mode","Cloud Sharpness","Cloud Tiling","Cloud Opacity","Cloud Wisps Opacity (Clear)","Cloud Wisps Opacity (Cloudy)","Cloud Wisps Color Intensity","Cloud Shadows Intensity When Overcast","Cloud Shadows Intensity When Sunny","Cloud Shadows Softness","Cloud Speed","Dynamic Clouds Brightness","Cloud Light Color (Night)","Volumetric Cloud Ambient Light Intensity","Volumetric Cloud Base Cloud Height","Cloud Coverage"]:
    try:print("UDS",k,sky.get_editor_property(k))
    except:pass
for name in ['Clouds/clouds_diverse','Sky/Cloud_Wisps','Clouds/CloudsAlpha','StaticClouds/StaticClouds_A','StaticClouds/StaticClouds_B','Clouds/CloudsTurbulence']:
    tex=must("/Game/UltraDynamicSky/Textures/"+name)
    print("TEX",name,tex.get_class().get_name(),tex.get_editor_property('compression_settings'),tex.get_editor_property('srgb'))
