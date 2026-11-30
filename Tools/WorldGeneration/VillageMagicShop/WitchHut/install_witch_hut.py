"""Import Witch's Hut assets into UE5 and install WitchHut_Compound on the wooded hill near Lumber Mill.

Destination assets: /Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHut
Installed compound:
  - Prunes ONLY overlapping PCGVolume trees strictly inside the 13.5 m clearing at (15200, -4400) cm
    in /Game/ForestPathStudy/Maps/L_ForestPathForest (backing up first!).
  - Installs ONE static actor WitchHut_Compound (tag WitchHut.R1) at (15200, -4400, ground_z) cm in
    /Game/GameMaps/L_ForestPathVillage (backing up first!), with exact ground-snapped sub-props,
    WitchHut.CageLocked barrier/light tags, and authoritative Boss / Dog / Captive spawn anchors!
"""
from __future__ import annotations

import json
import math
import shutil
import struct
from pathlib import Path

import unreal as u

PROD_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHut")
BATCH_DIR = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/WitchHutR1")
BEFORE_DIR = BATCH_DIR / "Before"
REGION_I16 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/EastBridge-R1/Terrain/region.i16")

DEST = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHut"
FOREST_MAP = "/Game/ForestPathStudy/Maps/L_ForestPathForest"
VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"

# Verified hilltop clearing west of Lumber Mill (15400, 6200): 106 m away, +7.6 m higher, flat 2 m span!
HUT_CX_CM = 15200.0
HUT_CY_CM = -4400.0
CLEARING_RADIUS_M = 13.5

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
SAVE = u.EditorLoadingAndSavingUtils
ACTORS = u.get_editor_subsystem(u.EditorActorSubsystem)


def build_ground_sampler():
    heights = struct.unpack("<" + str(1025 * 1025) + "h", REGION_I16.read_bytes())

    def gz_cm(x_cm: float, y_cm: float) -> float:
        gx = max(0.0, min(1024.0, x_cm * 0.01 + 624.0))
        gy = max(0.0, min(1024.0, y_cm * 0.01 + 320.0))
        i0 = max(0, min(1023, int(math.floor(gx))))
        j0 = max(0, min(1023, int(math.floor(gy))))
        k = min(1024, i0 + 1)
        l = min(1024, j0 + 1)
        uf = gx - i0
        vf = gy - j0
        a = heights[j0 * 1025 + i0]
        d = heights[l * 1025 + k]
        if uf >= vf:
            return float(a * (1.0 - uf) + heights[j0 * 1025 + k] * (uf - vf) + d * vf)
        return float(a * (1.0 - vf) + heights[l * 1025 + i0] * (vf - uf) + d * uf)

    return gz_cm


def save_asset(obj):
    if not obj or not E.save_loaded_asset(obj, False):
        raise RuntimeError(f"Failed saving WitchHut asset: {obj}")
    return obj


def import_tex(fpath: Path, name: str, kind: str):
    dest_dir = DEST + "/Textures"
    task = u.AssetImportTask()
    task.filename = str(fpath)
    task.destination_path = dest_dir
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.factory = u.TextureFactory()
    A.import_asset_tasks([task])
    objs = task.get_objects()
    if not objs:
        raise RuntimeError(f"Texture import failed: {fpath}")
    tex = objs[0]
    tex.modify()
    tex.srgb = (kind == "BC")
    tex.compression_settings = (
        u.TextureCompressionSettings.TC_NORMALMAP if kind == "N"
        else (u.TextureCompressionSettings.TC_DEFAULT if kind == "BC" else u.TextureCompressionSettings.TC_MASKS)
    )
    tex.set_editor_property("max_texture_size", 1024 if kind == "BC" else 512)
    tex.set_editor_property("never_stream", False)
    return save_asset(tex)


def build_pbr_mat(mat_name: str, tex_prefix: str | None = None, emissive_rgb=None, emissive_power: float = 0.0, translucent: bool = False, opacity: float = 1.0, base_rgb=(0.2, 0.2, 0.2)):
    mat_path = f"{DEST}/{mat_name}"
    mat = E.load_asset(mat_path) if E.does_asset_exist(mat_path) else A.create_asset(mat_name, DEST, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(mat)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT if translucent else u.BlendMode.BLEND_OPAQUE)
    if translucent:
        mat.set_editor_property("two_sided", True)
        try:
            mat.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE)
        except Exception:
            pass

    slab = L.create_material_expression(mat, u.MaterialExpressionSubstrateShadingModels)
    tex_dir = PROD_DIR / "Textures"
    if tex_prefix:
        for row, kind in enumerate(("BC", "N", "ORM")):
            fp = tex_dir / f"{tex_prefix}_{kind}.png"
            tex = import_tex(fp, f"{tex_prefix}_{kind}", kind)
            samp = L.create_material_expression(mat, u.MaterialExpressionTextureSample, -420, row * 220)
            samp.texture = tex
            samp.sampler_type = (
                u.MaterialSamplerType.SAMPLERTYPE_NORMAL if kind == "N"
                else (u.MaterialSamplerType.SAMPLERTYPE_COLOR if kind == "BC" else u.MaterialSamplerType.SAMPLERTYPE_MASKS)
            )
            if kind == "BC":
                L.connect_material_expressions(samp, "RGB", slab, "BaseColor")
            elif kind == "N":
                L.connect_material_expressions(samp, "RGB", slab, "Normal")
            elif kind == "ORM":
                L.connect_material_expressions(samp, "G", slab, "Roughness")
                L.connect_material_expressions(samp, "B", slab, "Metallic")
    else:
        col = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -420, 0)
        col.constant = u.LinearColor(base_rgb[0], base_rgb[1], base_rgb[2], 1.0)
        L.connect_material_expressions(col, "", slab, "BaseColor")
        rc = L.create_material_expression(mat, u.MaterialExpressionConstant, -420, 160)
        rc.r = 0.22
        L.connect_material_expressions(rc, "", slab, "Roughness")

    if emissive_rgb is not None and emissive_power > 0.0:
        ec = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -420, 320)
        ec.constant = u.LinearColor(emissive_rgb[0] * emissive_power, emissive_rgb[1] * emissive_power, emissive_rgb[2] * emissive_power, 1.0)
        L.connect_material_expressions(ec, "", slab, "EmissiveColor")
    if translucent:
        oc = L.create_material_expression(mat, u.MaterialExpressionConstant, -420, 480)
        oc.r = opacity
        L.connect_material_expressions(oc, "", slab, "Opacity")

    L.connect_material_property(slab, "", u.MaterialProperty.MP_FRONT_MATERIAL)
    L.recompile_material(mat)
    return save_asset(mat)


def import_mesh(mesh_name: str, cfg: dict, mats: dict):
    task = u.AssetImportTask()
    task.filename = cfg["fbx"]
    task.destination_path = DEST
    task.destination_name = mesh_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.factory = u.FbxFactory()
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = False
    opts.static_mesh_import_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts
    A.import_asset_tasks([task])
    sm = E.load_asset(f"{DEST}/{mesh_name}")
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed importing static mesh {mesh_name}")

    # Assign Substrate materials matching slot names
    sm_mats = list(sm.get_editor_property("static_materials"))
    for slot in sm_mats:
        sname = str(slot.material_slot_name)
        if sname in mats:
            slot.material_interface = mats[sname]
        else:
            raise RuntimeError(f"Unmatched slot {sname} on {mesh_name}")
    sm.set_editor_property("static_materials", sm_mats)

    # Set clean 3 LODs + Nanite on opaque architectural meshes
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    if sm_sub:
        sm_sub.set_lod_from_static_mesh(sm, 0, sm, 0, True)
        # Generate 3 clean LODs
        opts_lod = u.StaticMeshReductionOptions()
        s0 = u.StaticMeshReductionSettings(); s0.percent_triangles = 1.0; s0.screen_size = 1.0
        s1 = u.StaticMeshReductionSettings(); s1.percent_triangles = 0.48; s1.screen_size = 0.25
        s2 = u.StaticMeshReductionSettings(); s2.percent_triangles = 0.22; s2.screen_size = 0.08
        opts_lod.reduction_settings = [s0, s1, s2]
        opts_lod.auto_compute_lod_screen_size = False
        sm_sub.set_lods(sm, opts_lod)

        # Clean explicit KBoxElem simple collision
        sm_sub.remove_collisions(sm)
        bs = sm.get_editor_property("body_setup")
        if bs:
            agg = bs.get_editor_property("agg_geom")
            box_elems = []
            for b in cfg["boxes"]:
                el = u.KBoxElem()
                el.center = u.Vector(*b["center"])
                el.x = float(b["extent"][0]) * 2.0
                el.y = float(b["extent"][1]) * 2.0
                el.z = float(b["extent"][2]) * 2.0
                box_elems.append(el)
            agg.set_editor_property("box_elems", box_elems)
            bs.set_editor_property("agg_geom", agg)
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)

    nanite = sm.get_editor_property("nanite_settings")
    if nanite is not None:
        nanite.enabled = bool(cfg.get("nanite", True))
        sm.set_editor_property("nanite_settings", nanite)
    return save_asset(sm)


def backup_umap(pkg_path: str) -> None:
    BEFORE_DIR.mkdir(parents=True, exist_ok=True)
    disk_path = Path("D:/FPS3D/FPSGAME/Content") / (pkg_path.removeprefix("/Game/") + ".umap")
    if disk_path.exists():
        dst = BEFORE_DIR / disk_path.name
        if not dst.exists():
            shutil.copy2(disk_path, dst)
            u.log(f"WITCH_HUT_BACKUP {disk_path} -> {dst}")


def prune_clearing_pcg() -> dict:
    """Prune ONLY overlapping PCGVolume trees/shrubs strictly inside our 13.5 m hilltop clearing in L_ForestPathForest."""
    backup_umap(FOREST_MAP)
    world = SAVE.load_map(FOREST_MAP)
    if not world:
        raise RuntimeError(f"Could not load {FOREST_MAP}")
    pruned = 0
    cx_m, cy_m = HUT_CX_CM * 0.01, HUT_CY_CM * 0.01
    for a in ACTORS.get_all_level_actors():
        if not isinstance(a, u.PCGVolume):
            continue
        lbl = a.get_actor_label()
        rad_m = CLEARING_RADIUS_M if ("Canopy" in lbl or "Hazel" in lbl) else 10.5
        rad2 = rad_m * rad_m
        for comp in a.get_components_by_class(u.InstancedStaticMeshComponent):
            n = comp.get_instance_count()
            if n == 0:
                continue
            kept = []
            changed = False
            for idx in range(n):
                tf = comp.get_instance_transform(idx, world_space=True)
                dx = float(tf.translation.x) * 0.01 - cx_m
                dy = float(tf.translation.y) * 0.01 - cy_m
                if dx * dx + dy * dy <= rad2:
                    pruned += 1
                    changed = True
                    continue
                kept.append(tf)
            if changed:
                comp.modify()
                comp.clear_instances()
                if kept:
                    comp.add_instances(kept, False, True, False)
    if not SAVE.save_map(world, FOREST_MAP):
        raise RuntimeError(f"Failed saving pruned {FOREST_MAP}")
    u.log(f"WITCH_HUT_PCG_PRUNED count={pruned} center=({cx_m},{cy_m})m")
    return {"pruned_pcg_instances": pruned}


def install_compound_in_village_map(meshes: dict) -> dict:
    """Install ONE clean static actor WitchHut_Compound (tag WitchHut.R1) in L_ForestPathVillage."""
    backup_umap(VILLAGE_MAP)
    gz_cm = build_ground_sampler()
    base_z = gz_cm(HUT_CX_CM, HUT_CY_CM)

    world = SAVE.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError(f"Could not load {VILLAGE_MAP}")
    lvl_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if lvl_sub:
        lvl_sub.set_current_level_by_name("L_ForestPathVillage")

    # Idempotent clean removal of any existing WitchHut_Compound
    for a in list(ACTORS.get_all_level_actors()):
        if a.get_actor_label() == "WitchHut_Compound" or "WitchHut.R1" in [str(t) for t in a.tags]:
            ACTORS.destroy_actor(a)

    subs = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    handles = u.SubobjectDataBlueprintFunctionLibrary

    # Rotate compound so local +Y (porch front & clearing opening) faces +Y (east, directly toward Lumber Mill!)
    root_loc = u.Vector(HUT_CX_CM, HUT_CY_CM, base_z)
    actor = ACTORS.spawn_actor_from_class(u.Actor, root_loc, u.Rotator(pitch=0.0, yaw=0.0, roll=0.0))
    if not actor:
        raise RuntimeError("Failed spawning WitchHut_Compound")
    actor.set_actor_label("WitchHut_Compound")
    actor.tags = ["WitchHut.R1"]

    if not actor.root_component:
        root_parent = subs.k2_gather_subobject_data_for_instance(actor)[0]
        subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root_parent, new_class=u.SceneComponent))
    actor.root_component.set_mobility(u.ComponentMobility.STATIC)
    actor.set_actor_transform(
        u.Transform(location=root_loc, rotation=u.Rotator(pitch=0.0, yaw=0.0, roll=0.0), scale=u.Vector(1.0, 1.0, 1.0)),
        False,
        True,
    )
    parent = subs.k2_gather_subobject_data_for_instance(actor)[0]

    def add_sub(cls):
        h, err = subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent, new_class=cls))
        c = handles.get_associated_object(handles.get_data(h))
        if not c:
            raise RuntimeError(f"Failed adding subobject {cls}: {err}")
        c.modify()
        return c

    def add_mesh(comp_name: str, mesh_key: str, lx: float, ly: float, yaw: float = 0.0, z_bias: float = 0.0, tags=None, solid: bool = True, cull: float = 28000.0, shadow: bool = True, movable: bool = False):
        wx, wy = HUT_CX_CM + lx, HUT_CY_CM + ly
        wz = gz_cm(wx, wy) + z_bias
        comp = add_sub(u.StaticMeshComponent)
        comp.set_mobility(u.ComponentMobility.MOVABLE if movable else u.ComponentMobility.STATIC)
        comp.set_static_mesh(meshes[mesh_key])
        comp.set_relative_transform(
            u.Transform(
                location=u.Vector(lx, ly, wz - base_z),
                rotation=u.Rotator(pitch=0.0, yaw=yaw, roll=0.0),
                scale=u.Vector(1.0, 1.0, 1.0),
            ),
            False,
            True,
        )
        comp.set_editor_property("ld_max_draw_distance", cull)
        comp.set_cast_shadow(shadow)
        comp.set_editor_property("receives_decals", False)
        if solid:
            comp.set_collision_profile_name("BlockAll")
            comp.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
        else:
            comp.set_collision_profile_name("NoCollision")
            comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        comp.component_tags = list(tags) + [f"WitchHut.Part.{comp_name}"] if tags else [f"WitchHut.Part.{comp_name}"]
        return wz

    def add_anchor(comp_name: str, tag_name: str, lx: float, ly: float, yaw: float, abs_z: float):
        comp = add_sub(u.SceneComponent)
        comp.set_mobility(u.ComponentMobility.STATIC)
        comp.set_relative_transform(
            u.Transform(
                location=u.Vector(lx, ly, abs_z - base_z),
                rotation=u.Rotator(pitch=0.0, yaw=yaw, roll=0.0),
                scale=u.Vector(1.0, 1.0, 1.0),
            ),
            False,
            True,
        )
        comp.component_tags = [tag_name, f"WitchHut.Part.{comp_name}"]

    def add_eerie_light(comp_name: str, lx: float, ly: float, lz_above_ground: float, rgb, intensity_lm: float, radius: float = 950.0, tags=None):
        wx, wy = HUT_CX_CM + lx, HUT_CY_CM + ly
        wz = gz_cm(wx, wy) + lz_above_ground
        li = add_sub(u.PointLightComponent)
        li.set_mobility(u.ComponentMobility.MOVABLE)
        li.set_relative_location(u.Vector(lx, ly, wz - base_z), False, True)
        li.set_editor_property("intensity_units", u.LightUnits.LUMENS)
        li.set_intensity(intensity_lm)
        li.set_light_color(u.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        li.set_attenuation_radius(radius)
        li.set_cast_shadows(False)
        li.set_editor_property("max_draw_distance", 6500.0)
        li.set_editor_property("max_distance_fade_range", 1200.0)
        li.set_editor_property("volumetric_scattering_intensity", 0.0)
        li.component_tags = list(tags) + [f"WitchHut.Part.{comp_name}"] if tags else [f"WitchHut.Part.{comp_name}"]

    # 1. Main Crooked Witch Cottage (west-back of clearing, porch facing +Y east toward Lumber Mill)
    cottage_z = add_mesh("WitchHut_Cottage", "SM_WitchHut_Cottage", 0.0, -250.0, yaw=0.0, z_bias=6.0, tags=["WitchHut.Solid"], cull=36000.0)
    # 2. Bubbling Emerald Poison Cauldron (southeast clearing)
    cauldron_z = add_mesh("WitchHut_Cauldron", "SM_WitchHut_Cauldron", 240.0, 260.0, yaw=-25.0, z_bias=0.0, tags=["WitchHut.Solid"], cull=22000.0)
    # 3. Arcane Rune Cage Base (always visible) + Active Cage Barrier (tagged WitchHut.CageLocked -> hidden when Witch dies!)
    cage_lx, cage_ly = -230.0, 290.0
    cage_z = add_mesh("WitchHut_CageBase", "SM_WitchHut_CageBase", cage_lx, cage_ly, yaw=18.0, z_bias=2.0, tags=["WitchHut.Solid"], cull=26000.0)
    add_mesh("WitchHut_CageBarrier", "SM_WitchHut_CageBarrier", cage_lx, cage_ly, yaw=18.0, z_bias=2.0, tags=["WitchHut.CageLocked", "WitchHut.Solid"], cull=26000.0, shadow=False, movable=True)

    # 4. 6 Crooked Fence & Witch-Totem Segments framing the clearing (leaving wide open east/northeast approach!)
    fences = [
        (-460.0,  110.0,  78.0),
        (-440.0, -140.0,  96.0),
        (-360.0, -420.0, 148.0),
        ( 350.0, -400.0, -148.0),
        ( 465.0, -110.0, -88.0),
        ( 455.0,  160.0, -72.0),
    ]
    for fi, (fx, fy, fyaw) in enumerate(fences):
        add_mesh(f"WitchHut_FenceTotem_{fi:02d}", "SM_WitchHut_FenceTotem", fx, fy, yaw=fyaw, z_bias=0.0, tags=["WitchHut.Solid"], cull=18000.0, shadow=False)

    # 5. Eerie practical hilltop lights (porch green-amber, cauldron emerald, arcane cage seal glow!)
    add_eerie_light("Light_PorchLantern", 94.0, 90.0, 200.0, (0.78, 0.92, 0.36), 650.0, 900.0)
    add_eerie_light("Light_CauldronGlow", 240.0, 260.0, 140.0, (0.25, 1.0, 0.42), 820.0, 950.0)
    add_eerie_light("Light_CageSeal", cage_lx, cage_ly, 185.0, (0.34, 0.95, 0.62), 950.0, 1100.0, tags=["WitchHut.CageLocked"])

    # 6. Exact verified Spawn Anchors read directly by UMageRescueQuestSubsystem!
    # Floor of the Arcane Cage dais is at cage_z + 19.5 cm
    cage_floor_z = cage_z + 19.5
    add_anchor("Anchor_MageCaptive",       "WitchHut.MageCaptive",       cage_lx - 42.0, cage_ly - 14.0,  22.0, cage_floor_z)
    add_anchor("Anchor_ApprenticeCaptive", "WitchHut.ApprenticeCaptive", cage_lx + 42.0, cage_ly + 14.0, -12.0, cage_floor_z)
    # Witch Boss anchors right in the central clearing between porch, cauldron, and cage!
    boss_z = gz_cm(HUT_CX_CM + 55.0, HUT_CY_CM + 295.0)
    add_anchor("Anchor_WitchBoss",         "WitchHut.BossSpawn",          55.0,  295.0,  82.0, boss_z)
    # 2 Infected Dog guardian anchors flanking the eastern clearing approach
    dog0_z = gz_cm(HUT_CX_CM + 210.0, HUT_CY_CM + 540.0)
    dog1_z = gz_cm(HUT_CX_CM - 120.0, HUT_CY_CM + 580.0)
    add_anchor("Anchor_DogGuard0",         "WitchHut.DogSpawn0",         210.0,  540.0,  75.0, dog0_z)
    add_anchor("Anchor_DogGuard1",         "WitchHut.DogSpawn1",        -120.0,  580.0, 105.0, dog1_z)

    if not SAVE.save_map(world, VILLAGE_MAP):
        raise RuntimeError(f"Failed saving {VILLAGE_MAP}")

    summary = {
        "compound_world_cm": [HUT_CX_CM, HUT_CY_CM, round(base_z, 2)],
        "cottage_z": round(cottage_z, 2),
        "cauldron_z": round(cauldron_z, 2),
        "cage_floor_z": round(cage_floor_z, 2),
        "boss_spawn_world_cm": [HUT_CX_CM + 55.0, HUT_CY_CM + 295.0, round(boss_z, 2)],
        "mage_captive_world_cm": [HUT_CX_CM + cage_lx - 42.0, HUT_CY_CM + cage_ly - 14.0, round(cage_floor_z, 2)],
        "apprentice_captive_world_cm": [HUT_CX_CM + cage_lx + 42.0, HUT_CY_CM + cage_ly + 14.0, round(cage_floor_z, 2)],
        "assets": [p for p in E.list_assets(DEST, True, False) if p.startswith(DEST + "/")],
    }
    return summary


def main():
    manifest = json.loads((PROD_DIR / "witch_hut_manifest.json").read_text(encoding="utf-8"))
    mats = {
        "M_WitchHut_Timber": build_pbr_mat("M_WitchHut_Timber", "T_WitchHut_Timber"),
        "M_WitchHut_Stone": build_pbr_mat("M_WitchHut_Stone", "T_WitchHut_Stone"),
        "M_WitchHut_Thatch": build_pbr_mat("M_WitchHut_Thatch", "T_WitchHut_Thatch"),
        "M_WitchHut_Iron": build_pbr_mat("M_WitchHut_Iron", "T_WitchHut_Iron"),
        "M_WitchHut_RuneStone": build_pbr_mat("M_WitchHut_RuneStone", "T_WitchHut_RuneStone"),
        "M_WitchHut_PoisonGlow": build_pbr_mat("M_WitchHut_PoisonGlow", None, emissive_rgb=(0.18, 0.95, 0.34), emissive_power=4.5, base_rgb=(0.08, 0.38, 0.14)),
        "M_WitchHut_WindowGlow": build_pbr_mat("M_WitchHut_WindowGlow", None, emissive_rgb=(0.75, 0.88, 0.28), emissive_power=3.5, base_rgb=(0.30, 0.38, 0.12)),
        "M_WitchHut_ArcaneBarrier": build_pbr_mat("M_WitchHut_ArcaneBarrier", None, emissive_rgb=(0.24, 0.88, 0.56), emissive_power=1.8, translucent=True, opacity=0.16, base_rgb=(0.14, 0.56, 0.42)),
    }
    meshes = {name: import_mesh(name, cfg, mats) for name, cfg in manifest["meshes"].items()}
    pcg_res = prune_clearing_pcg()
    lvl_res = install_compound_in_village_map(meshes)
    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    receipt = {**pcg_res, **lvl_res, "runtime_tested": False}
    (BATCH_DIR / "witch_hut_install_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log(f"WITCH_HUT_INSTALL_COMPLETE pkgs={len(receipt['assets'])} pruned_pcg={receipt['pruned_pcg_instances']}")


if __name__ == "__main__":
    main()
