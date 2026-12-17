from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA20"
src=source/"PlanA20"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA20")
garden=hm+"/PlanA20"

for task in ("foliage","surfaces"):
    run=recipe/(task+".py")
    exec(compile(run.read_text(encoding='utf8'),str(run),'exec'),{'__name__':'__main__'})
if hasattr(u,"AssetCompilingManager"):
    manager=u.AssetCompilingManager
    (manager.get() if hasattr(manager,"get") else manager.get_asset_compiling_manager()).finish_all_compilation()
