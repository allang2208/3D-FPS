"""Read cooked-facing mine asset settings in a fresh UE 5.8 commandlet, without saving packages."""
import json,os
from pathlib import Path
import unreal as u

project=Path(__file__).resolve().parents[3]
root="/Game/Monsters/MineZombies/MagicCrystalObelisk"
events="/Game/Dungeons/UniversalEvents/MineEvents"
lib=u.EditorAssetLibrary
sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.StaticMeshEditorSubsystem()
result={"meshes":{},"textures":{},"materials":{},"audio":{},"animations":{},"missing":[]}
def get(o,k,d=None):
    try:return o.get_editor_property(k)
    except Exception:return d

def matdata(m):
    if not m:return None
    key=m.get_path_name().split(".")[0]
    if key in result["materials"]:return key
    parent=m
    while isinstance(parent,u.MaterialInstance):
        parent=get(parent,"parent")
    row=dict(master=parent.get_path_name().split(".")[0] if parent else "",blend=str(get(parent,"blend_mode")),two_sided=get(parent,"two_sided"))
    for k in ["nanite","instanced_static_meshes","skeletal_mesh","clothing"]:
        row[k]=get(parent,"used_with_"+k)
    result["materials"][key]=row
    return key

paths=set(p.split(".")[0] for p in lib.list_assets(root,recursive=True,include_folder=False))
paths.update(events+"/Meshes/SM_DungeonEvent_"+role for role in ("LostSpellbook","LostSpellbook_Book","BrokenCrystalDagger","BrokenCrystalDagger_Wisp"))
paths.update(events+"/Materials/M_CAV_LostSpellbook_"+name for name in ("Dissolve","Gold","Indigo"))
for path in sorted(paths):
    obj=lib.load_asset(path)
    if not obj:
        result["missing"].append(path)
        continue
    if isinstance(obj,u.StaticMesh):
        nan=get(obj,"nanite_settings")
        body=get(obj,"body_setup")
        lods=int(sm.get_lod_count(obj))
        stats=dict(nanite=get(nan,"enabled"),tangents=get(nan,"explicit_tangents"),fallback=get(nan,"fallback_percent_triangles"),
                   target=str(get(nan,"fallback_target")),generate=str(get(nan,"generate_fallback")),lods=lods,
                   tris=[int(obj.get_num_triangles(i)) for i in range(lods)],
                   verts=[int(sm.get_number_verts(obj,i)) for i in range(lods)],
                   convex=int(sm.get_convex_collision_count(obj)),simple=int(sm.get_simple_collision_count(obj)),
                   trace=str(get(body,"collision_trace_flag")),slots=[matdata(s.material_interface) for s in obj.static_materials],
                   slot_names=[str(s.material_slot_name) for s in obj.static_materials])
        result["meshes"][path]=stats
        u.log("MINE_SM "+path+" "+str(stats["tris"])+" Nanite "+str(stats["nanite"]))
    elif isinstance(obj,u.MaterialInterface):
        matdata(obj)
    elif isinstance(obj,u.Texture2D):
        result["textures"][path]=dict(size=[obj.blueprint_get_size_x(),obj.blueprint_get_size_y()],srgb=get(obj,"srgb"),
            compression=str(get(obj,"compression_settings")),never_stream=get(obj,"never_stream"),group=str(get(obj,"lod_group")))
    elif isinstance(obj,u.SoundWave):
        result["audio"][path]=dict(loop=get(obj,"looping"),duration=get(obj,"duration"),channels=get(obj,"num_channels"),
                                   loading=str(get(obj,"loading_behavior")),compression=str(get(obj,"sound_asset_compression_type")))
    elif isinstance(obj,u.AnimSequence):
        result["animations"][path]=dict(skeleton=get(obj,"skeleton").get_path_name(),seconds=obj.get_play_length())
# CDO-only pass; no spawned world, no gameplay.
cdo=u.get_default_object(u.MagicCrystalObelisk)
res=u.get_default_object(u.ObeliskResearcher)
combat=lib.load_asset(root+"/CombatV5/Animations/A_MCO_ResearcherEmerge")
researcher=lib.load_asset("/Game/Monsters/MineZombies/BlueCrystalResearcher/Meshes/SK_BlueCrystalResearcher")
anim_sk=get(combat,"skeleton")
res_sk=get(researcher,"skeleton")
components={}
for cp in cdo.get_components_by_class(u.SceneComponent):
    row={k:get(cp,k) for k in ("visible_in_ray_tracing","affect_distance_field_lighting","receives_decals","cast_shadow","volumetric_scattering_intensity","max_draw_distance","ld_max_draw_distance","capsule_radius","capsule_half_height")}
    components[cp.get_name()]={k:v for k,v in row.items() if v is not None}
result["cdo"]=dict(components=components,actors={cls.get_name():dict(replicates=get(cls,"replicates"),net_update_frequency=get(cls,"net_update_frequency")) for cls in [cdo,res,u.get_default_object(u.ScorchedFireMage),u.get_default_object(u.BlueCrystalKnight),u.get_default_object(u.DungeonRandomEventNode)]},
    researcher_skeleton=res_sk.get_path_name(),emerge_skeleton_match=bool(anim_sk and res_sk and anim_sk==res_sk))
u.log("MINE_CDO "+json.dumps(result["cdo"]["actors"])+" climb_match="+str(result["cdo"]["emerge_skeleton_match"]))
tag=os.environ.get("MINE_AUDIT_TAG","before")
file=project/"Work/MagicCrystalObelisk"/("mine-assets-"+tag+".json")
file.parent.mkdir(parents=True,exist_ok=True)
file.write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf-8")
u.log("MINE_READ "+str(file)+" "+str({k:len(v) for k,v in result.items()}))
