from pathlib import Path
import unreal as u
exec((Path(__file__).parent/"common.py").read_text(encoding="utf8"))
exec((recipe.parent/"PlanA20/lib.py").read_text(encoding="utf8"))
lib.make_directory(garden)
mpc_name="MPC_HM_GardenLight"
mpc_path=garden+"/"+mpc_name
clean(mpc_path)
if lib.does_asset_exist(mpc_path):
    clock=must(mpc_path)
else:
    clock=tools.create_asset(mpc_name,garden,u.MaterialParameterCollection,u.MaterialParameterCollectionFactoryNew())
    hr=u.CollectionScalarParameter()
    hr.set_editor_property("parameter_name","HM_GardenHour")
    hr.set_editor_property("default_value",12.)
    clock.set_editor_property("scalar_parameters",[hr])
    save(clock)
def binding(mat,c):
    return [str(x.get_editor_property('input_name')) for x in c.get_editor_property('inputs')]
slots=[
    ("PlanA28/Materials/M_HM_A28_DryLeaf","autumn.ush","PlanA29"),
    ("PlanA29/Materials/M_HM_A29_Undergrowth","herb.ush","PlanA29"),
    ("PlanA24/Materials/M_HM_A24_Nursery","soil.ush","PlanA24")]
report={}
for sub,filename,prev in slots:
    path=hm+"/"+sub
    package=root/"Content"/(path[6:]+".uasset")
    if not package.resolve().is_relative_to(root.resolve()):raise RuntimeError("Requires a private material "+str(package))
    clean(path)
    mat=must(path)
    c=ed.get_material_property_input_node(mat,u.MaterialProperty.MP_BASE_COLOR)
    if not isinstance(c,u.MaterialExpressionCustom):raise RuntimeError("No shader at "+path)
    code=c.get_editor_property("code").replace("\r","").strip()
    base=(recipe.parent/prev/filename).read_text(encoding="utf-8").strip()
    fresh=(recipe/filename).read_text(encoding="utf-8").strip()
    if code!=base and "HM30." not in code:raise RuntimeError("Different baseline: "+path)
    mat.modify();c.modify()
    if "GardenHour" not in binding(mat,c):
        param=expression(mat,u.MaterialExpressionCollectionParameter,-1480,2760,collection=clock,parameter_name="HM_GardenHour")
        connect_inputs(c,{"GardenHour":param})
    c.set_editor_property('code',fresh)
    ed.recompile_material(mat)
    save(mat)
    report[path]=dict(source=filename,clock=mpc_path,sha256=hashlib.sha256(package.read_bytes()).hexdigest())
    print("HM30 SAVED",path,flush=True)
receipt("materials",report)
print("HM30 COMPLETE",len(report))
