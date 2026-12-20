"""UE 5.8. Read-only inventory of the active village defense meshes, including doors and debris."""
import json, os, re
from pathlib import Path
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
SOURCE = Path(__file__).resolve().parents[3] / "Source/FPSGAME/WorldGeneration"
OUT = Path(os.environ["VILLAGE_DEFENSE_BATCH"])
RUN = os.environ.get("VILLAGE_DEFENSE_PHASE", "before")
BASE = "/Game/WorldGeneration/TemperateHills/"
KIT = BASE + "HighVillageDefense/"
CASTLE = KIT + "ChapelGatehouse/"
KEEP = CASTLE + "SquareKeep/"
ENERGY = "/Game/WorldGeneration/HillsNightRaid/TownEnergy/AmberR4/"
ASSETS = u.EditorAssetLibrary
ED = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
catalog = {}

def add(group, folder, words):
    for word in words.split():
        catalog[folder+"SM_"+word] = group

def all_meshes(group,folder):
    for f in sorted((ROOT/"Content"/folder.removeprefix("/Game/")).glob("SM_*.uasset")):
        catalog[folder+f.stem]=group

add("low_wall",CASTLE,"VillageWallRepairedA VillageWallRepairedB VillageWallPierRepaired VillageWallPierRuined VillageWallRuinedA VillageWallRuinedB VillageWallRuinedC VillageWallRuinedD")
add("rubble",BASE+"VillageMasonry/ReliefMeshes/","StoneChunkA StoneChunkB VillageWallRubbleA VillageWallRubbleB")
add("wood_gate",BASE+"VillageDefenses/","GateWide GateWideRight GateNarrow GateNarrowRight GateHingeMount GateHingeMountRight")
add("rubble",BASE+"VillageDefenses/","WoodShard")
add("high_wall",CASTLE,"HighWall HighWallCorner")
add("gate",KEEP,"HighPortalGalleryEast HighPortalGalleryWest GateWroughtGrilleEast GateWroughtGrilleWest GateReleaseHandle")
add("wall_fragments",CASTLE," ".join("HighWallShard_%02d"%i for i in range(9)))
add("stair_fragments",KIT+"Fracture/"," ".join("StairShard_%02d"%i for i in range(18)))
add("stairs",KIT,"WallAccessStairs")
add("tower",KEEP,"HighWatchtower")
add("plinth",BASE+"VillageWallRoots/","VillagePlinthHighCorner VillagePlinthHighWall VillagePlinthLowWall VillagePlinthPier")
add("workshop",BASE+"VillageMechanicalWorkshop/","GarrisonWorkshop GarrisonAssemblyBay")
add("workshop_doors",BASE+"AbandonedVillage/Doors/","VillageDoorLeaf_Workshop_L VillageDoorLeaf_Workshop_R")
for path in re.findall(r'(/Game/WorldGeneration/TemperateHills/Village(?:Carpenter|Blacksmith)/[^".]+/SM_[^".]+)',(SOURCE/"VillageMechanicalWorkshop.cpp").read_text(encoding="utf-8-sig")):
    catalog[path]="shared_dressing"
all_meshes("hoist",KIT+"Hoist/")
all_meshes("placement",KIT+"PlacementPreview/")
all_meshes("siege",KIT+"SiegeEngines/")
all_meshes("spire",KIT+"LightningSpire/")
all_meshes("turret",KIT+"SmartTurret/")
all_meshes("searchlight",KIT+"Searchlight12/")
all_meshes("kettle",BASE+"HotOil/")
add("power",ENERGY,"TE_Plinth TE_Crystal TE_Harness TE_Veins TE_Link TE_Dust")
add("light_volume",BASE+"ShopLighting/","VillageLightCone")
add("shared_lighting","/Game/UnrealNormandy/StaticMeshes/","Props_Lantern_02A")
add("shared_lighting","/Game/UndergroundTunnel/Meshes/Props/","ChainLink01a")
add("shared_lighting","/Game/Props/RomanColumn20260915/","BronzeTorch")

def prop(obj,key,default=None):
    try:return obj.get_editor_property(key)
    except Exception:return default

def boxes(sm):
    geometry=prop(prop(sm,"body_setup"),"agg_geom")
    result=[]
    for box in prop(geometry,"box_elems",[]):
        center,angles=box.get_editor_property("center"),box.get_editor_property("rotation")
        result.append([center.x,center.y,center.z,angles.pitch,angles.yaw,angles.roll,
                       *(box.get_editor_property(axis) for axis in ("x","y","z"))])
    return result

def inspect_mesh(sm,group,path):
    ns=sm.get_editor_property("nanite_settings")
    bs=sm.get_editor_property("body_setup")
    ag=prop(bs,"agg_geom")
    mats=[]
    for slot in sm.static_materials:
        m=slot.material_interface
        base=m
        while isinstance(base,u.MaterialInstance):
            base=prop(base,"parent")
        mats.append(dict(slot=str(slot.material_slot_name),path=m.get_path_name() if m else None,
                         base=base.get_path_name() if base else None,blend=str(prop(base,"blend_mode")),
                         nanite=prop(base,"used_with_nanite"),ism=prop(base,"used_with_instanced_static_meshes")))
    b=sm.get_bounding_box()
    size=b.max-b.min
    return dict(group=group,path=path,nanite=ns.enabled,explicit=prop(ns,"explicit_tangents"),
                fallback=str(prop(ns,"generate_fallback")),fallback_pct=prop(ns,"fallback_percent_triangles"),
                lod=[sm.get_num_triangles(i) for i in range(sm.get_num_lods())],
                screens=list(ED.get_lod_screen_sizes(sm)),materials=mats,boxes=boxes(sm),
                collision={k:len(prop(ag,k+"_elems",[])) for k in ("box","sphere","sphyl","convex")},
                trace=str(prop(bs,"collision_trace_flag")),size=[round(v,2) for v in (size.x,size.y,size.z)],
                zmin=round(b.min.z,2),kb=(ROOT/"Content"/(path[6:]+".uasset")).stat().st_size//1024)

if __name__=="__main__":
    rows=[]
    for path,group in sorted(catalog.items()):
        if RUN=="stage_read" and not (ROOT/"Content"/(path[6:]+".uasset")).exists():
            continue
        try:
            asset=ASSETS.load_asset(path)
            rows.append(inspect_mesh(asset,group,path) if asset else dict(path=path,group=group,error="not loaded"))
        except Exception as exc:
            rows.append(dict(path=path,group=group,error=str(exc)))
    (OUT/(RUN+".json")).write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf8")
    u.log("DEFENSE_INVENTORY count=%d errors=%d"%(len(rows),sum("error" in r for r in rows)))
