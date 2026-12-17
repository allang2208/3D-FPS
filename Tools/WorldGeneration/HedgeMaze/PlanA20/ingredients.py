from pathlib import Path
import unreal as u
exec((Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/"Tools/WorldGeneration/HedgeMaze/PlanA19/common.py").read_text(encoding="utf8"))
recipe=root/"Tools/WorldGeneration/HedgeMaze/PlanA20"
src=source/"PlanA20"
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA20")
garden=hm+"/PlanA20"
# Read the existing art graph and the map's authored sky properties for the new pass.
if (batch/"graphs19.json").exists():
    raise RuntimeError("Original V19 graphs are already preserved. Use author.py to rebuild this batch.")
data={}
for key in ["Paving","Yew","Ashlar","Tips","Vine","Litter","Soil"]:
    path=path_for(key) if key!="Soil" else hm+"/Materials/M_HM_V18_GardenBedSoil"
    m=must(path)
    c=custom(m)
    data[key]=dict(code=c.get_editor_property("code"),path=path,inputs=[str(p.get_editor_property('input_name')) for p in c.get_editor_property('inputs')])
    print(key,data[key]["inputs"])
receipt("graphs19",data)
map_path="/Game/GameMaps/Design/L_HedgeMaze_Subject"
w=u.EditorLoadingAndSavingUtils.load_map(map_path)
for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
    if "Ultra_Dynamic_Sky" in a.get_class().get_name():
        print("SKY",a.get_actor_label())
        for k in ["Moon Light Intensity","Sky Light Intensity","Moon Indirect Lighting Intensity","Moon Source Angle Scale","Moon Source Angle Softness","Moon Light Color","Render Moon Directional Light","Moon Light Volumetric Scattering Intensity"]:
            try: print(k,a.get_editor_property(k))
            except Exception: pass
    if isinstance(a,u.PostProcessVolume):
        pp=a.get_editor_property("settings")
        print("VOLUME",a.get_actor_label(),a.get_editor_property("priority"),pp.get_editor_property("color_offset_shadows"),pp.get_editor_property("film_toe"))
