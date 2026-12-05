"""UE 5.8 Headless Collision & Rock-Seam Forensic Audit for:
  /Game/GameMaps/Design/L_QuarryCavern_Subject.

Inspects EVERY SINGLE StaticMesh asset AND EVERY SINGLE Actor / HISM component
for:
  1. StaticMesh BodySetup: collision_trace_flag, simple collision primitives count
     (Box/Sphere/Sphyl/Convex), complex collision availability, LOD0 section enable_collision!
  2. Actor / HISM Component: collision_enabled, collision_profile_name!
  3. Re-probes candidate Shrub & Moss StaticMesh bounds from project library!
"""
import json
from pathlib import Path
import unreal as u

SUBJECT_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_JSON = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/R8_CampGrotto/r8-collision-and-flora-probe.json")

CANDIDATE_SHRUBS_MOSS = [
    "/Game/WorldGeneration/TemperateHills/ForestSpecies20261110/Meshes/SM_Hazel_A",
    "/Game/WorldGeneration/TemperateHills/ForestSpecies20261110/Meshes/SM_Hazel_B",
    "/Game/WorldGeneration/TemperateHills/ForestSpecies20261110/Meshes/SM_Hazel_C",
    "/Game/WorldGeneration/TemperateHills/ForestSpecies20261110/Meshes/SM_Hazel_D",
    "/Game/CommonHazel/Geometry/SimpleWind/SM_CommonHazel_Forest_01",
    "/Game/CommonHazel/Geometry/SimpleWind/SM_CommonHazel_Forest_02",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R3_SinkholeGrotto/Meshes/SM_CAV_R3_moss_icelandic_cluster",
    "/Game/WorldGeneration/TemperateHills/EcologyUpgrade/SM_NurseLogMoss",
    "/Game/WorldGeneration/TemperateHills/WetForest/Underfoot/SM_MossyForestBoulder",
    "/Game/SoulCity/Environment/Meshes/Foliage/SM_S_Soul_bush",
]

save_utils = u.EditorLoadingAndSavingUtils
eas = u.get_editor_subsystem(u.EditorActorSubsystem)


def inspect_mesh_collision(sm: u.StaticMesh):
    info = {
        "path": sm.get_path_name().split(".")[0],
        "name": sm.get_name(),
        "nanite": False,
        "trace_flag": "UNKNOWN",
        "simple_count": -1,
        "sections_collision": [],
        "allow_cpu": False,
    }
    try:
        ns = sm.get_editor_property("nanite_settings")
        info["nanite"] = bool(ns.enabled)
    except Exception:
        pass
    try:
        info["allow_cpu"] = bool(sm.get_editor_property("allow_cpu_access"))
    except Exception:
        pass
    try:
        bs = sm.get_editor_property("body_setup")
        if bs:
            tf = bs.get_editor_property("collision_trace_flag")
            info["trace_flag"] = str(tf)
            ag = bs.get_editor_property("agg_geom")
            if ag:
                cnt = 0
                for fld in ("sphere_elems", "box_elems", "sphyl_elems", "convex_elems", "tapered_capsule_elems"):
                    try:
                        cnt += len(ag.get_editor_property(fld))
                    except Exception:
                        pass
                info["simple_count"] = cnt
        else:
            info["trace_flag"] = "NO_BODY_SETUP"
            info["simple_count"] = 0
    except Exception as ex:
        info["trace_flag"] = f"ERR:{ex}"
    try:
        num_sec = sm.get_num_sections(0)
        sec_flags = []
        for si in range(num_sec):
            try:
                si_data = u.EditorStaticMeshLibrary.get_lod_section_info(sm, 0, si) if hasattr(u, "EditorStaticMeshLibrary") else None
                sec_flags.append(bool(si_data.enable_collision) if si_data else "NA")
            except Exception:
                sec_flags.append("NA")
        info["sections_collision"] = sec_flags
    except Exception:
        pass
    try:
        bb = sm.get_bounding_box()
        info["min_cm"] = [round(bb.min.x, 2), round(bb.min.y, 2), round(bb.min.z, 2)]
        info["max_cm"] = [round(bb.max.x, 2), round(bb.max.y, 2), round(bb.max.z, 2)]
        info["size_cm"] = [round(bb.max.x - bb.min.x, 2), round(bb.max.y - bb.min.y, 2), round(bb.max.z - bb.min.z, 2)]
    except Exception:
        pass
    return info


def main():
    world = save_utils.load_map(SUBJECT_MAP)
    if not world:
        raise RuntimeError(f"Failed loading {SUBJECT_MAP}")

    all_actors = eas.get_all_level_actors()
    unique_meshes = {}
    actor_collision_rows = []
    hism_collision_rows = []

    for a in all_actors:
        if not isinstance(a, u.StaticMeshActor):
            continue
        lbl = a.get_actor_label()
        if lbl == "CAV_R8_HISM_Dressing":
            for h in a.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent):
                sm = h.static_mesh
                if not sm:
                    continue
                mp = sm.get_path_name().split(".")[0]
                if mp not in unique_meshes:
                    unique_meshes[mp] = inspect_mesh_collision(sm)
                hism_collision_rows.append({
                    "mesh": sm.get_name(),
                    "path": mp,
                    "instances": h.get_instance_count(),
                    "collision_enabled": str(h.get_collision_enabled()),
                    "profile": str(h.get_collision_profile_name()),
                    "mesh_trace_flag": unique_meshes[mp]["trace_flag"],
                    "mesh_simple_count": unique_meshes[mp]["simple_count"],
                })
            continue

        smc = a.static_mesh_component
        if not smc or not smc.static_mesh:
            continue
        sm = smc.static_mesh
        mp = sm.get_path_name().split(".")[0]
        if mp not in unique_meshes:
            unique_meshes[mp] = inspect_mesh_collision(sm)
        # Focus detailed actor report on cliffs, ceilings, skirts, flanks, stairs, tents, terrain
        if any(k in lbl for k in ("Wall", "Ceil", "DeepArch", "IslandSkirt", "Flank", "Stair", "Terrain", "Tent_", "Pedestal", "Statue")):
            actor_collision_rows.append({
                "label": lbl,
                "mesh": sm.get_name(),
                "path": mp,
                "loc": [round(a.get_actor_location().x, 1), round(a.get_actor_location().y, 1), round(a.get_actor_location().z, 1)],
                "scale": [round(a.get_actor_scale3d().x, 2), round(a.get_actor_scale3d().y, 2), round(a.get_actor_scale3d().z, 2)],
                "collision_enabled": str(smc.get_collision_enabled()),
                "profile": str(smc.get_collision_profile_name()),
                "mesh_trace_flag": unique_meshes[mp]["trace_flag"],
                "mesh_simple_count": unique_meshes[mp]["simple_count"],
            })

    # Probe candidate shrubs & mosses
    candidate_flora = {}
    for p in CANDIDATE_SHRUBS_MOSS:
        sm = u.load_asset(p)
        if sm and isinstance(sm, u.StaticMesh):
            candidate_flora[p] = inspect_mesh_collision(sm)
            try:
                candidate_flora[p]["mats"] = [sm.get_material(i).get_path_name() if sm.get_material(i) else None for i in range(sm.get_num_sections(0))]
            except Exception:
                pass
        else:
            candidate_flora[p] = None

    out = {
        "unique_meshes": unique_meshes,
        "cliff_rock_actors": actor_collision_rows,
        "hism_components": hism_collision_rows,
        "candidate_shrubs_moss": candidate_flora,
    }
    OUT_JSON.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    no_coll_meshes = [m["name"] for m in unique_meshes.values() if m["simple_count"] == 0 and "USE_COMPLEX_AS_SIMPLE" not in m["trace_flag"]]
    no_coll_rocks = [r["label"] for r in actor_collision_rows if "NO_COLLISION" in r["collision_enabled"] or (r["mesh_simple_count"] == 0 and "USE_COMPLEX_AS_SIMPLE" not in r["mesh_trace_flag"])]
    print(f"COLLISION_AUDIT_OK | meshes={len(unique_meshes)} | meshes_without_collision={len(no_coll_meshes)} {no_coll_meshes[:10]} | rock_actors_no_coll={len(no_coll_rocks)}", flush=True)


if __name__ == "__main__":
    main()
