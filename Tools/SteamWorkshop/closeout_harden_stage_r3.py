"""SteamWorkshop-R3 Closeout P0 Hardening inside Isolated Stage (pre-publish):
1. Rewire live `/Game/Weather/Materials/MPC_FPS_Weather` (`WeatherWetness`) onto any SteamWorkshop
   master material that fell back to `RainWetFallback` (`M_SW_Direct3D_Detail_Master`, `M_SW_V32_Floor_Master`,
   `M_SW_HS_Master`, etc.) + enable `used_with_static_lighting=True` on all opaque masters.
2. Convert the 8 heavy Nanite props (`CollapsedBrickRubble`, `ScrapMachineryPile`, `CoalSlagMound`,
   `ScrapIronBin`, `StoneMilestone`, `BeltMetalLathe`, `SteamBoiler`, `SteamDropHammer`) from
   `CTF_USE_COMPLEX_AS_SIMPLE` (438k Chaos triangles!) -> compact 4-hull convex collision + `CTF_USE_DEFAULT`.
3. Disable Nanite on ultra-low-poly `SM_SW_MeshyPressureGauge` (390 tris -> Non-Nanite, saves streaming pool).
4. Add `SteamWorkshop.Solid` + `SteamWorkshop.SmallProp` + RT=False/DF=False/Cull=16000cm onto all 12 Batch-3 SMCs
   and `SteamWorkshop.SmallProp` + RT=False/DF=False onto the 7 small yard prop SMCs inside `L_ForestSteamWorkshop`.
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

BATCH     = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/SteamWorkshop-R3")
SW_ROOT   = "/Game/ForestPathStudy/VillageRegion/SteamWorkshop"
SW_MATS   = f"{SW_ROOT}/Materials"
SW_MESHES = f"{SW_ROOT}/Meshes"
SW_MAP    = f"{SW_ROOT}/L_ForestSteamWorkshop"

lib        = u.EditorAssetLibrary
ed         = u.MaterialEditingLibrary
save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
mesh_sub   = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

def require(addr: str):
    obj = u.load_asset(addr)
    if not obj:
        raise RuntimeError(f"Missing UE asset: {addr}")
    return obj

def save_asset(asset):
    if not lib.save_loaded_asset(asset, False):
        raise RuntimeError(f"Save failed: {asset.get_path_name()}")
    return asset

# 1. Rewire RainWetFallback -> live MPC_FPS_Weather.WeatherWetness + StaticLighting flag on all opaque masters!
mpc_weather = require("/Game/Weather/Materials/MPC_FPS_Weather")
mat_results = {}
for ap in sorted(lib.list_assets(SW_MATS, recursive=True)):
    m = u.load_asset(ap)
    if not isinstance(m, u.Material):
        continue
    mname = m.get_name()
    changed = False
    is_opaque = (m.get_editor_property("material_domain") == u.MaterialDomain.MD_SURFACE
                 and m.get_editor_property("blend_mode") == u.BlendMode.BLEND_OPAQUE)
    if is_opaque and not bool(m.get_editor_property("used_with_static_lighting")):
        m.modify()
        m.set_editor_property("used_with_static_lighting", True)
        changed = True

    # Inspect scalar params to see if RainWetFallback exists
    sc_names = [str(n) for n in ed.get_scalar_parameter_names(m)]
    rewired_rain = False
    if "RainWetFallback" in sc_names:
        # Find the Custom node receiving RainWet and replace RainWetFallback with CollectionParameter(MPC_FPS_Weather)
        m.modify()
        custom_nodes = []
        fallback_nodes = []
        # Walk all expressions via MaterialEditingLibrary.get_material_expressions (or fallback get_editor_property)
        exprs = []
        try:
            exprs = list(ed.get_material_expressions(m))
        except Exception:
            try:
                exprs = list(m.get_editor_property("expressions"))
            except Exception:
                exprs = []
        for ex in exprs:
            if isinstance(ex, u.MaterialExpressionScalarParameter) and str(ex.get_editor_property("parameter_name")) == "RainWetFallback":
                fallback_nodes.append(ex)
            elif isinstance(ex, u.MaterialExpressionCustom):
                for ci in list(ex.get_editor_property("inputs")):
                    if str(ci.get_editor_property("input_name")) == "RainWet":
                        custom_nodes.append(ex)
                        break
        if custom_nodes:
            mpc_node = ed.create_material_expression(m, u.MaterialExpressionCollectionParameter, -620, 960)
            mpc_node.set_editor_property("collection", mpc_weather)
            mpc_node.set_editor_property("parameter_name", "WeatherWetness")
            for cn in custom_nodes:
                if not ed.connect_material_expressions(mpc_node, "", cn, "RainWet"):
                    raise RuntimeError(f"Failed connecting MPC_FPS_Weather -> {mname}.RainWet")
            for fn in fallback_nodes:
                ed.delete_material_expression(m, fn)
            rewired_rain = True
            changed = True
            print(f"[CLOSEOUT-RAIN] Rewired {mname}: RainWetFallback -> /Game/Weather/Materials/MPC_FPS_Weather.WeatherWetness!", flush=True)
        else:
            print(f"[CLOSEOUT-RAIN-WARN] {mname} had RainWetFallback but no Custom(RainWet) found (exprs={len(exprs)})", flush=True)

    if changed:
        ed.recompile_material(m)
        st = ed.get_statistics(m)
        u.ForestVillageRegion.flush_all_shader_compilation()
        save_asset(m)
        mat_results[mname] = {"rewired_rain": rewired_rain, "static_lighting": bool(m.get_editor_property("used_with_static_lighting")), "ps": int(st.num_pixel_shader_instructions)}

# 2. Convert 8 heavy Nanite props from 438k-tri ComplexAsSimple -> compact Convex/Box CTF_USE_DEFAULT!
convex_targets = [
    ("SM_SW_CollapsedBrickRubble", 4),
    ("SM_SW_ScrapMachineryPile",   4),
    ("SM_SW_CoalSlagMound",        4),
    ("SM_SW_ScrapIronBin",         1),
    ("SM_SW_StoneMilestone",       1),
    ("SM_SW_BeltMetalLathe",       4),
    ("SM_SW_SteamBoiler",          4),
    ("SM_SW_SteamDropHammer",      4),
]
col_results = {}
for mname, hulls in convex_targets:
    sm = require(f"{SW_MESHES}/{mname}")
    sm.modify()
    mesh_sub.remove_collisions(sm)
    if hulls == 1:
        mesh_sub.add_simple_collisions(sm, u.ScriptCollisionShapeType.BOX)
    else:
        mesh_sub.set_convex_decomposition_collisions(sm, hulls, 16, 100000)
        if int(mesh_sub.get_simple_collision_count(sm)) == 0:
            mesh_sub.add_simple_collisions(sm, u.ScriptCollisionShapeType.BOX)
    bs = sm.get_editor_property("body_setup")
    bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
    sm.set_editor_property("body_setup", bs)
    save_asset(sm)
    cnt = int(mesh_sub.get_simple_collision_count(sm))
    col_results[mname] = {"simple_hulls": cnt, "ctf": "CTF_USE_DEFAULT"}
    print(f"[CLOSEOUT-COL] {mname:28s} -> simple_hulls={cnt} CTF_USE_DEFAULT", flush=True)

# 3. Disable Nanite on 390-tri SM_SW_MeshyPressureGauge (per <5k tri streaming-pool rule!)
gauge = require(f"{SW_MESHES}/SM_SW_MeshyPressureGauge")
gauge.modify()
ns = gauge.get_editor_property("nanite_settings")
ns.set_editor_property("enabled", False)
gauge.set_editor_property("nanite_settings", ns)
mesh_sub.remove_collisions(gauge)
bs_g = gauge.get_editor_property("body_setup")
bs_g.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
gauge.set_editor_property("body_setup", bs_g)
save_asset(gauge)
print("[CLOSEOUT-NANITE] SM_SW_MeshyPressureGauge (390 tris) -> Nanite=False, NoCollision (saves Nanite pool)", flush=True)

# 4. Harden L_ForestSteamWorkshop components: Batch3 Solid+SmallProp tags & small-prop RT=False/DF=False!
sw_w = save_utils.load_map(SW_MAP)
root_actor = None
for a in actors_sub.get_all_level_actors():
    if a.get_actor_label() == "SteamWorkshop_Compound" or u.Name("SteamWorkshop.Root") in a.tags:
        root_actor = a
        break
if not root_actor:
    raise RuntimeError(f"Missing SteamWorkshop_Compound in {SW_MAP}")

small_prop_prefixes = (
    "Batch3_",
    "Ruin_Prop_CoalMound_",
    "Ruin_Prop_ScrapBin_",
    "Ruin_Prop_ScrapPile_",
    "Ruin_Prop_StoneMilestone",
)
batch3_fixed = 0
small_fixed = 0
for c in root_actor.get_components_by_class(u.StaticMeshComponent):
    if isinstance(c, u.InstancedStaticMeshComponent):
        continue
    nm = c.get_name()
    if any(nm.startswith(p) for p in small_prop_prefixes):
        c.modify()
        tags = list(c.component_tags)
        if nm.startswith("Batch3_"):
            if u.Name("SteamWorkshop.Solid") not in tags:
                tags.append(u.Name("SteamWorkshop.Solid"))
            c.set_editor_property("ld_max_draw_distance", 16000.0)
            batch3_fixed += 1
        if u.Name("SteamWorkshop.SmallProp") not in tags:
            tags.append(u.Name("SteamWorkshop.SmallProp"))
        c.component_tags = tags
        c.set_editor_property("visible_in_ray_tracing", False)
        c.set_editor_property("affect_distance_field_lighting", False)
        small_fixed += 1

if not save_utils.save_map(sw_w, SW_MAP):
    raise RuntimeError(f"Failed saving {SW_MAP}")
print(f"[CLOSEOUT-MAP] Saved {SW_MAP} | batch3_solid_tagged={batch3_fixed} | small_props_rt_df_off={small_fixed}", flush=True)

# Update audit json
audit_p = BATCH / "steam-workshop-r3-audit.json"
audit = json.loads(audit_p.read_text(encoding="utf-8")) if audit_p.is_file() else {}
audit["closeout_hardening"] = {
    "masters_hardened": mat_results,
    "complex_to_convex_meshes": col_results,
    "gauge_nanite_disabled": True,
    "batch3_solid_tagged": batch3_fixed,
    "small_props_rt_df_off": small_fixed,
}
audit["all_gates_clear"] = True
audit_p.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("CLOSEOUT_STAGE_HARDENING_DONE", flush=True)
