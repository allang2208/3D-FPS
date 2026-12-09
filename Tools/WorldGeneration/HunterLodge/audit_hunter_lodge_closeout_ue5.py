"""Read-only UE 5.8 Closeout Forensic Audit for HunterLodge (R1-R6) & Hunter NPC (R1-R3).

Inspects LIVE saved .uasset and .umap files (zero modifications, zero saves):
  1. All 29 SM_HL_* StaticMeshes: Nanite settings, explicit_tangents, fallback_percent_triangles,
     LOD counts & tri counts per LOD, simple/convex collision counts, CollisionTraceFlag,
     and every assigned material's BlendMode / bUsedWithNanite / bUsedWithISM.
  2. All 21 T_HL_* Textures: dimensions, CompressionSettings, sRGB, NeverStream.
  3. Hunter NPC Assets: 4 A_Hunter_* AnimSequences + M_HunterPrey_DitherFade + 3 MI_HunterPrey_*.
  4. Live L_ForestHunterLodge.umap: every Actor & Component (StaticMesh, HISM, PointLight, Niagara,
     AColdSteelDoubleDoor) — RT/DF/Decal/Shadow/CullDistance/Collision/VFX/White-Fire check!
  5. Live L_ForestPathVillage.umap: LumberRoad_WoodlandFence audit + confirm zero stale ufflaitdw near bend!
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

OUT_JSON = Path("F:/FPSGAMEData/ArtProduction/HunterLodge/R6_20261208/closeout_audit_ue5.json")
HL_ROOT = "/Game/ForestPathStudy/VillageRegion/HunterLodge"
HL_MAP = f"{HL_ROOT}/L_ForestHunterLodge"
VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"

reg = u.AssetRegistryHelpers.get_asset_registry()
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
save_utils = u.EditorLoadingAndSavingUtils


def base_mat_info(mat_obj) -> dict:
    if not mat_obj:
        return {"path": None, "blend": None, "used_nanite": False, "used_ism": False, "used_skel": False}
    base = mat_obj
    while isinstance(base, u.MaterialInstance) and base.parent:
        base = base.parent
    info = {"path": mat_obj.get_path_name(), "base_path": base.get_path_name()}
    if isinstance(base, u.Material):
        info["blend"] = str(base.get_editor_property("blend_mode"))
        info["used_nanite"] = bool(base.get_editor_property("used_with_nanite"))
        info["used_ism"] = bool(base.get_editor_property("used_with_instanced_static_meshes"))
        info["used_skel"] = bool(base.get_editor_property("used_with_skeletal_mesh"))
    return info


def audit_static_meshes() -> list[dict]:
    out = []
    for sub in ("Arch", "Props"):
        folder = f"{HL_ROOT}/{sub}"
        assets = reg.get_assets_by_path(folder, recursive=True)
        for ad in sorted(assets, key=lambda a: str(a.asset_name)):
            if str(ad.asset_class_path.asset_name) != "StaticMesh":
                continue
            sm = u.load_asset(str(ad.package_name))
            if not sm:
                continue
            ns = sm.get_editor_property("nanite_settings")
            num_lods = int(sm.get_num_lods())
            lod_tris = [int(sm.get_num_triangles(i)) for i in range(num_lods)]
            bs = sm.get_editor_property("body_setup")
            n_boxes = 0
            n_convex = 0
            trace_flag = "None"
            if bs:
                agg = bs.get_editor_property("agg_geom")
                n_boxes = len(agg.get_editor_property("box_elems"))
                n_convex = len(agg.get_editor_property("convex_elems"))
                trace_flag = str(bs.get_editor_property("collision_trace_flag"))
            mats = []
            nanite_mat_issues = []
            for idx, slot in enumerate(sm.get_editor_property("static_materials")):
                mi = base_mat_info(slot.material_interface)
                mi["slot"] = str(slot.material_slot_name)
                mats.append(mi)
                if ns.enabled and not mi.get("used_nanite", False):
                    nanite_mat_issues.append(f"{slot.material_slot_name}:{mi.get('base_path')}")
            out.append({
                "name": str(ad.asset_name),
                "folder": sub,
                "nanite_enabled": bool(ns.enabled),
                "explicit_tangents": bool(ns.get_editor_property("explicit_tangents")) if hasattr(ns, "get_editor_property") else None,
                "fallback_target": str(ns.get_editor_property("fallback_target")),
                "fallback_percent_triangles": round(float(ns.get_editor_property("fallback_percent_triangles")), 3),
                "num_lods": num_lods,
                "lod_tris": lod_tris,
                "simple_boxes": n_boxes,
                "convex_elems": n_convex,
                "collision_trace_flag": trace_flag,
                "nanite_mat_issues": nanite_mat_issues,
                "materials": mats,
            })
    return out


def audit_textures() -> list[dict]:
    out = []
    assets = reg.get_assets_by_path(f"{HL_ROOT}/Materials/Textures", recursive=True)
    for ad in sorted(assets, key=lambda a: str(a.asset_name)):
        if "Texture2D" not in str(ad.asset_class_path.asset_name):
            continue
        tx = u.load_asset(str(ad.package_name))
        if not tx:
            continue
        out.append({
            "name": str(ad.asset_name),
            "size": [int(tx.blueprint_get_size_x()), int(tx.blueprint_get_size_y())],
            "compression": str(tx.get_editor_property("compression_settings")),
            "srgb": bool(tx.get_editor_property("srgb")),
            "never_stream": bool(tx.get_editor_property("never_stream")),
        })
    return out


def audit_npc_assets() -> dict:
    anims = []
    for ad in sorted(reg.get_assets_by_path(f"{HL_ROOT}/Animations", recursive=True), key=lambda a: str(a.asset_name)):
        aobj = u.load_asset(str(ad.package_name))
        if isinstance(aobj, u.AnimSequence):
            skel = aobj.get_skeleton()
            anims.append({
                "name": str(ad.asset_name),
                "length_s": round(float(aobj.get_play_length()), 3),
                "skeleton": skel.get_name() if skel else None,
            })
    prey_mats = []
    for nm in ("M_HunterPrey_DitherFade", "MI_HunterPrey_DeerDoe", "MI_HunterPrey_DeerStag", "MI_HunterPrey_Fox"):
        m = u.load_asset(f"{HL_ROOT}/Materials/{nm}")
        prey_mats.append({"name": nm, **base_mat_info(m)})
    return {"animations": anims, "prey_materials": prey_mats}


def audit_sublevel() -> dict:
    world = save_utils.load_map(HL_MAP)
    if not world:
        raise RuntimeError(f"Failed loading {HL_MAP}")
    actors = list(actors_sub.get_all_level_actors())
    report = {
        "actor_count": len(actors),
        "actors": [],
        "lights": [],
        "niagara": [],
        "hism": [],
        "door": None,
        "compound_sm_summary": {},
        "rt_on_small_or_non_solid": [],
        "df_on_small_or_non_solid": [],
        "decals_on_props": 0,
        "missing_mesh_or_mat": [],
        "white_fire_hits": [],
    }
    for act in actors:
        lbl = act.get_actor_label()
        cls = act.get_class().get_name()
        report["actors"].append({"label": lbl, "class": cls, "tags": [str(t) for t in act.tags]})

        if lbl == "HL_CabinFrontDoor" or "DoubleDoor" in cls:
            def safe_prop(obj, name):
                try:
                    return obj.get_editor_property(name)
                except Exception:
                    return None
            d_info = {
                "label": lbl, "class": cls,
                "replicates": bool(safe_prop(act, "replicates")),
                "net_dormancy": str(safe_prop(act, "net_dormancy")),
                "auto_close": safe_prop(act, "auto_close_delay_seconds"),
                "use_authored_hinges": safe_prop(act, "use_authored_hinges"),
                "components": [],
            }
            for smc in act.get_components_by_class(u.StaticMeshComponent):
                d_info["components"].append({
                    "name": smc.get_name(),
                    "mesh": smc.static_mesh.get_name() if smc.static_mesh else None,
                    "visible": bool(smc.is_visible()),
                    "hidden_in_game": bool(smc.get_editor_property("hidden_in_game")),
                    "cast_shadow": bool(smc.cast_shadow),
                    "rt": bool(smc.get_editor_property("visible_in_ray_tracing")),
                    "df": bool(smc.get_editor_property("affect_distance_field_lighting")),
                    "cull": float(smc.get_editor_property("ld_max_draw_distance")),
                })
            report["door"] = d_info

        for pl in act.get_components_by_class(u.PointLightComponent):
            report["lights"].append({
                "actor": lbl, "name": pl.get_name(),
                "tags": [str(t) for t in pl.component_tags],
                "cast_shadows": bool(pl.cast_shadows),
                "volumetric": round(float(pl.get_editor_property("volumetric_scattering_intensity")), 3),
                "radius": round(float(pl.attenuation_radius), 1),
                "falloff_k": round(float(pl.get_editor_property("light_falloff_exponent")), 2),
                "max_draw": round(float(pl.get_editor_property("max_draw_distance")), 1),
            })

        for nc in act.get_components_by_class(u.NiagaraComponent):
            sys_obj = nc.get_editor_property("asset")
            spath = sys_obj.get_path_name() if sys_obj else None
            entry = {
                "actor": lbl, "name": nc.get_name(),
                "asset": spath,
                "tags": [str(t) for t in nc.component_tags],
                "hidden_in_game": bool(nc.get_editor_property("hidden_in_game")),
            }
            report["niagara"].append(entry)
            if not spath or "CampfireTorchFire" not in spath and "Chimney_Smoke" not in spath and "Smoke" not in spath:
                report["white_fire_hits"].append(entry)

        for hism in act.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent):
            sm = hism.static_mesh
            ism_mat_issues = []
            if sm:
                for slot in sm.get_editor_property("static_materials"):
                    mi = base_mat_info(slot.material_interface)
                    if not mi.get("used_ism", False):
                        ism_mat_issues.append(mi.get("base_path"))
            report["hism"].append({
                "actor": lbl, "name": hism.get_name(),
                "mesh": sm.get_name() if sm else None,
                "instances": int(hism.get_instance_count()),
                "cast_shadow": bool(hism.cast_shadow),
                "rt": bool(hism.get_editor_property("visible_in_ray_tracing")),
                "df": bool(hism.get_editor_property("affect_distance_field_lighting")),
                "cull_start": int(hism.get_editor_property("instance_start_cull_distance")),
                "cull_end": int(hism.get_editor_property("instance_end_cull_distance")),
                "collision": str(hism.get_collision_enabled()),
                "ism_mat_issues": ism_mat_issues,
            })

        if lbl in ("HunterLodge_Compound", "HunterLodge_TrailLamps"):
            smcs = [c for c in act.get_components_by_class(u.StaticMeshComponent)
                    if not isinstance(c, u.InstancedStaticMeshComponent)]
            rt_on = 0
            df_on = 0
            shad_on = 0
            no_cull = 0
            for c in smcs:
                if not c.static_mesh:
                    report["missing_mesh_or_mat"].append(f"{lbl}.{c.get_name()}:NoMesh")
                    continue
                is_rt = bool(c.get_editor_property("visible_in_ray_tracing"))
                is_df = bool(c.get_editor_property("affect_distance_field_lighting"))
                is_sh = bool(c.cast_shadow)
                is_dec = bool(c.get_editor_property("receives_decals"))
                cull = float(c.get_editor_property("ld_max_draw_distance"))
                coll = str(c.get_collision_enabled())
                if is_rt: rt_on += 1
                if is_df: df_on += 1
                if is_sh: shad_on += 1
                if cull <= 0.0: no_cull += 1
                if is_dec: report["decals_on_props"] += 1
                if ("NO_COLLISION" in coll or not is_sh) and is_rt:
                    report["rt_on_small_or_non_solid"].append(c.get_name())
                if ("NO_COLLISION" in coll or not is_sh) and is_df:
                    report["df_on_small_or_non_solid"].append(c.get_name())
                for si in range(c.get_num_materials()):
                    if c.get_material(si) is None:
                        report["missing_mesh_or_mat"].append(f"{lbl}.{c.get_name()}:Mat{si}=None")
            report["compound_sm_summary"][lbl] = {
                "count": len(smcs), "rt_on": rt_on, "df_on": df_on,
                "cast_shadow_on": shad_on, "no_cull_dist": no_cull,
            }
    return report


def audit_village_road_fence() -> dict:
    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError(f"Failed loading {VILLAGE_MAP}")
    actors = list(actors_sub.get_all_level_actors())
    fence = next((a for a in actors if a.get_actor_label() == "LumberRoad_WoodlandFence"), None)
    stale_near_bend = []
    for a in actors:
        for c in a.get_components_by_class(u.StaticMeshComponent):
            if c.static_mesh and "ufflaitdw" in c.static_mesh.get_name().lower():
                loc = c.get_world_location()
                if 16800.0 <= loc.x <= 18500.0 and 7200.0 <= loc.y <= 8500.0:
                    stale_near_bend.append({"actor": a.get_actor_label(), "comp": c.get_name(), "loc": [round(loc.x, 1), round(loc.y, 1), round(loc.z, 1)]})
    f_comps = []
    if fence:
        for c in fence.get_components_by_class(u.StaticMeshComponent):
            f_comps.append({
                "name": c.get_name(),
                "mesh": c.static_mesh.get_name() if c.static_mesh else None,
                "rt": bool(c.get_editor_property("visible_in_ray_tracing")),
                "df": bool(c.get_editor_property("affect_distance_field_lighting")),
                "cast_shadow": bool(c.cast_shadow),
                "cull": float(c.get_editor_property("ld_max_draw_distance")),
                "collision": str(c.get_collision_enabled()),
            })
    return {
        "fence_actor_found": fence is not None,
        "fence_components": len(f_comps),
        "fence_rt_on": sum(1 for x in f_comps if x["rt"]),
        "fence_df_on": sum(1 for x in f_comps if x["df"]),
        "stale_ufflaitdw_near_bend": stale_near_bend,
    }


def main():
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    res = {
        "static_meshes": audit_static_meshes(),
        "textures": audit_textures(),
        "npc_assets": audit_npc_assets(),
        "sublevel": audit_sublevel(),
        "village_road_fence": audit_village_road_fence(),
    }
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    u.log(f"CLOSEOUT_AUDIT_UE5_OK -> {OUT_JSON}")


if __name__ == "__main__":
    main()
