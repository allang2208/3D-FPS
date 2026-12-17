from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA20"
src=source/"PlanA20"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA20")
garden=hm+"/PlanA20"

sky=u.get_default_object(u.load_class(None,"/Game/UltraDynamicSky/Blueprints/Ultra_Dynamic_Sky.Ultra_Dynamic_Sky_C"))
for key in ["Moon Light Intensity","Sky Light Intensity","Moon Indirect Lighting Intensity","Moon Source Angle Scale","Moon Source Angle Softness","Moon Light Color","Render Moon Directional Light","Moon Light Volumetric Scattering Intensity"]:
    try: print(key,sky.get_editor_property(key))
    except Exception as err: print(key,str(err))
