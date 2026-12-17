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

for row in json.loads((batch/"hills.json").read_text()):
    mesh=must(row["path"])
    opts=mesh.get_editor_property("nanite_settings")
    (batch/(mesh.get_name()+".txt")).write_text(opts.export_text(),encoding="utf8")
    print(mesh.get_name(),len(opts.export_text()))
m=must(hm+"/Materials/M_HM_V6_FlagstoneRelief")
for i in range(36):
    t=u.find_object(m,"MaterialExpressionTextureObject_"+str(i))
    if t and 'Height' in str(t.get_editor_property('texture')):print("HEIGHT",i,t.get_editor_property('texture').get_path_name(),str(t.get_editor_property("sampler_type")))
