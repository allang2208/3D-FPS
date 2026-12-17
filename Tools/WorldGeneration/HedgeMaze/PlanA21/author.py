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

for name in ("plants","surfaces","sky"):
    path=recipe/(name+".py")
    exec(compile(path.read_text(encoding="utf8"),str(path),"exec"),{"__name__":"__main__"})
if hasattr(u,'AssetCompilingManager'):
    acm=u.AssetCompilingManager
    (acm.get() if hasattr(acm,"get") else acm.get_asset_compiling_manager()).finish_all_compilation()
