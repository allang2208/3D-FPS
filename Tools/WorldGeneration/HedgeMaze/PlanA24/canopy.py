from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA24"
src=source/"PlanA24"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA24")
garden=hm+"/PlanA24"
(batch/"Before").mkdir(exist_ok=True,parents=True)
src.mkdir(exist_ok=True,parents=True)
old=hm+"/PlanA23"

resume_canopy=True
exec((recipe/"author.py").read_text(encoding="utf8"))
for name in [records["Paving"]["path"],garden+"/Materials/M_HM_A24_Nursery",garden+"/Materials/M_HM_A24_Litter"]:
    clean(name)
    finish(must(name))
prune()
print("HM24 saved",len(saved))
