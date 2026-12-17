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

for stage in ("plants","surfaces","import"):
    task=recipe/(stage+".py")
    exec(compile(task.read_text(encoding="utf8"),str(task),"exec"),{"__name__":"__main__"})
if hasattr(u,'AssetCompilingManager'):
    acm=u.AssetCompilingManager
    (acm.get() if hasattr(acm,"get") else acm.get_asset_compiling_manager()).finish_all_compilation()
