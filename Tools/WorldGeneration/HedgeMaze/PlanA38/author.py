from pathlib import Path
import unreal as u
exec((Path(__file__).parent/"common.py").read_text(encoding="utf8"))
exec((recipe.parent/"PlanA20/lib.py").read_text(encoding="utf8"))
folder=out+'/Meshes'
lib.make_directory(folder)
m=must(hm+'/PlanA28/Materials/M_HM_A28_DryLeaf')
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
kit=json.loads((src/"kit.json").read_text())
spec=json.loads((recipe.parent/"PlanA28/recipe.json").read_text(encoding="utf8"))
saved={}
tiers={}
for key,part in kit.items():
    clean(folder+"/"+part["name"])
    sm=import_piece(part["name"])
    sm.modify()
    # These blades rely on their authored silhouette chains, with no voxel or alpha-card fallback.
    ns=sm.get_editor_property("nanite_settings")
    ns.enabled=False
    sm.set_editor_property("nanite_settings",ns)
    sub.remove_collisions(sm)
    for i,fn in enumerate(part["lods"][1:],1):
        if sub.import_lod(sm,i,str(src/"Meshes"/fn))!=i:raise RuntimeError(fn)
    for j in range(len(sm.get_editor_property("static_materials"))):sm.set_material(j,m)
    radius=sm.get_bounds().sphere_radius
    screen=[1.]+[min(cap,round(radius/cm,5)) for cm,cap in zip(spec["lod_reference_cm"],(.84,.44,.27))]
    sub.set_lod_screen_sizes(sm,screen)
    save(sm)
    saved[key]=sm.get_path_name().split('.')[0]
    tiers[key]=dict(radius_cm=radius,screen=screen,triangles=part["tris"])
    receipt('meshes',saved);receipt('lods',tiers)
    print("HM38 saved",key,screen,flush=True)
