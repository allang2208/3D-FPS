"""Redridge Iron Mine — Street Lamp Lantern Mount & Emission Alignment Fix (2026-12-23).

Fixes all 11 Iron Mine outdoor street lamp posts that previously only placed bare
`SM_Stable_YardLampPost` posts with floating PointLights (+345..351 cm above the wooden
post cap) and zero lantern meshes:
  - 4 yard lamp posts in `/Game/ForestPathStudy/VillageRegion/IronMine/L_ForestIronMine`
    (`IronMine_Compound`, tag `IronMine.R1`, state `IronMine.Restored`)
  - 7 haul-road lamp posts in `/Game/GameMaps/L_ForestPathVillage`
    (`IronMine_HaulRoadFixtures`, tag `IronMine.RoadFixtures`)

What this headless UE 5.8 script does (`-NullRHI -Multiprocess -NoAssetRegistryCacheWrite`):
  1. Backs up both `.umap` files (idempotent SHA-256 snapshot) to:
       `F:/FPSGAMEData/ArtProduction/IronMine/LampLanternFix_20261223/Before/Content/...`
  2. Measures exact `SM_Stable_YardLampPost` forged J-hook saddle geometry from UE 5.8 LOD0
     mesh vertices (via GeometryScript): `hook_local = (37.13, 0.16, 230.52) cm`.
  3. Reuses 100% approved resident assets (+0.00 MB VRAM):
       - Lantern mesh: `/Game/UnrealNormandy/StaticMeshes/SM_Props_Lantern_02A` (`Height = 36 cm`)
       - Forged hanging bail ring: `/Game/UndergroundTunnel/Meshes/Props/SM_ChainLink01a` +
         `/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterIron`
         (1 batched `InstancedStaticMeshComponent` per actor; bridges J-hook cradle `Z=230.5 cm`
         cleanly into `SM_Props_Lantern_02A`'s conical cap crown `Z=227.5 cm` with zero gap!)
       - Wick material: `/Game/WorldGeneration/TemperateHills/ShopLighting/MI_StaffLampWick`
         (auto-linked by `VillageDistantGlow.cpp` for daytime sleep & night warm gold glow)
       - IES profile: `/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_LanternCage`
  4. Moves every paired `UPointLightComponent` from above the wooden post finial cap down to
     the exact center of the hanging lantern's glowing glass/wick (`bottom_z + 0.45 * height_cm`),
     aligned to `ue5-lighting-workflow` (`Unitless`, `k=8.0`, `R=1800/1850 cm`, `3250K`,
     `InvExp=0.76`, `CastShadows=False`, `VolumetricScattering=0.0`, `FRotator(-90, Yaw, 0)`).
     Because `VillageDistantGlow` anchors `VolumetricConeISM` and distant halos directly to
     `Light->GetComponentLocation()`, moving the light automatically aligns the volumetric
     glow cone & ground pool right beneath the hanging lantern hood.
  5. Idempotent: removes any prior `IronMine.YardLampLantern` / `IronMine.RoadLampLantern`
     components before recreating, never touches Worker Shelter interior lamps, and writes
     a full SHA-256 receipt to:
       `F:/FPSGAMEData/ArtProduction/IronMine/LampLanternFix_20261223/receipt.json`
"""
from __future__ import annotations

import datetime
import hashlib
import json
import math
import shutil
from pathlib import Path

import unreal as u

CONTENT_ROOT = Path("D:/FPS3D/FPSGAME/Content")
BATCH_DIR = Path("F:/FPSGAMEData/ArtProduction/IronMine/LampLanternFix_20261223")
BEFORE_CONTENT = BATCH_DIR / "Before" / "Content"
RECEIPT_PATH = BATCH_DIR / "receipt.json"

IRON_MINE_MAP = "/Game/ForestPathStudy/VillageRegion/IronMine/L_ForestIronMine"
VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"

POST_MESH_PATH = "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/SM_Stable_YardLampPost.SM_Stable_YardLampPost"
LANTERN_MESH_PATH = "/Game/UnrealNormandy/StaticMeshes/SM_Props_Lantern_02A.SM_Props_Lantern_02A"
CHAIN_MESH_PATH = "/Game/UndergroundTunnel/Meshes/Props/SM_ChainLink01a.SM_ChainLink01a"
IRON_MAT_PATH = "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterIron.M_CarpenterIron"
WICK_MAT_PATH = "/Game/WorldGeneration/TemperateHills/ShopLighting/MI_StaffLampWick.MI_StaffLampWick"
IES_PATH = "/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_LanternCage.IES_LanternCage"

FALLBACK_HOOK_LOCAL = (37.13, 0.0, 230.52)
LANTERN_HEIGHT_CM = 36.0   # Well-proportioned outdoor street lantern with ~16 cm clearance from oak post & iron brace
BAIL_RING_HEIGHT_CM = 8.5  # Forged-iron hanging bail loop interlocking J-hook saddle (Z=230.5) & cap crown (Z=227.5)
LANTERN_CULL_CM = 8500.0   # Matches AVillageRoadLamp::TorchBody cull distance

TAG_YARD_LANTERN = "IronMine.YardLampLantern"
TAG_ROAD_LANTERN = "IronMine.RoadLampLantern"
TAG_RESTORED = "IronMine.Restored"

SAVE_UTILS = u.EditorLoadingAndSavingUtils
LEVEL_SUB = u.get_editor_subsystem(u.LevelEditorSubsystem)
ACTORS_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)
SUB_SYS = u.get_engine_subsystem(u.SubobjectDataSubsystem)
SUB_FN = u.SubobjectDataBlueprintFunctionLibrary


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def disk_files(pkg: str, is_map: bool = False) -> list[Path]:
    clean = pkg.split(".")[0]
    stem = CONTENT_ROOT / clean[len("/Game/"):]
    exts = (".umap", ".uexp", ".ubulk", ".uptnl") if is_map else (".uasset", ".uexp", ".ubulk", ".uptnl")
    return [Path(str(stem) + ext) for ext in exts if Path(str(stem) + ext).exists()]


def backup_pkg(pkg: str, is_map: bool = False) -> list[dict]:
    records = []
    for src in disk_files(pkg, is_map=is_map):
        rel = src.relative_to(CONTENT_ROOT)
        dst = BEFORE_CONTENT / rel
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        records.append({
            "disk_path": str(src),
            "backup_path": str(dst),
            "before_size_bytes": dst.stat().st_size,
            "before_sha256": sha256_file(dst),
        })
    return records


def after_files(pkg: str, is_map: bool = False) -> list[dict]:
    return [
        {"disk_path": str(p), "after_size_bytes": p.stat().st_size, "after_sha256": sha256_file(p)}
        for p in disk_files(pkg, is_map=is_map)
    ]


def add_subobj(actor, cls):
    parent = SUB_SYS.k2_gather_subobject_data_for_instance(actor)[0]
    handle, reason = SUB_SYS.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent, new_class=cls))
    obj = SUB_FN.get_associated_object(SUB_FN.get_data(handle))
    if not obj:
        raise RuntimeError(f"add_new_subobject failed for {cls}: {reason}")
    return obj


def remove_tagged_components(actor, tag_str: str) -> int:
    removed = 0
    handles = SUB_SYS.k2_gather_subobject_data_for_instance(actor)
    root_h = handles[0]
    to_remove = []
    for h in handles[1:]:
        obj = SUB_FN.get_associated_object(SUB_FN.get_data(h))
        if isinstance(obj, u.SceneComponent):
            ctags = [str(t) for t in obj.get_editor_property("component_tags")]
            if tag_str in ctags:
                to_remove.append(h)
    if to_remove:
        SUB_SYS.delete_subobjects(root_h, to_remove)
        removed = len(to_remove)
    return removed


def extract_mesh_vertices(sm: u.StaticMesh) -> list[tuple[float, float, float]]:
    """Read LOD0 vertex positions from a StaticMesh via UE 5.8 GeometryScript."""
    try:
        dm = u.DynamicMesh()
        opts = u.GeometryScriptCopyMeshFromAssetOptions()
        lod = u.GeometryScriptMeshReadLOD()
        lod.lod_type = u.GeometryScriptLODType.RENDER_DATA
        lod.lod_index = 0
        u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(sm, dm, opts, lod)
        res = u.GeometryScript_MeshQueries.get_all_vertex_positions(dm, False)
        vlist = None
        if isinstance(res, tuple):
            for item in res:
                if isinstance(item, u.GeometryScriptVectorList):
                    vlist = item
                    break
        elif isinstance(res, u.GeometryScriptVectorList):
            vlist = res
        if vlist is None:
            raise RuntimeError("No GeometryScriptVectorList in return")
        vecs = u.GeometryScript_List.convert_vector_list_to_array(vlist)
        return [(float(v.x), float(v.y), float(v.z)) for v in vecs]
    except Exception as exc:
        u.log_warning(f"[IM-LAMP-FIX] Vertex query fallback ({sm.get_name()}): {exc}")
        return []


def measure_hook_and_lantern(post_sm: u.StaticMesh, lantern_sm: u.StaticMesh, chain_sm: u.StaticMesh) -> dict:
    """Measure exact forged J-hook cradle on SM_Stable_YardLampPost, SM_Props_Lantern_02A & SM_ChainLink01a."""
    post_bb = post_sm.get_bounding_box()
    lan_bb = lantern_sm.get_bounding_box()
    ch_bb = chain_sm.get_bounding_box()

    lan_min = (float(lan_bb.min.x), float(lan_bb.min.y), float(lan_bb.min.z))
    lan_max = (float(lan_bb.max.x), float(lan_bb.max.y), float(lan_bb.max.z))
    lan_h_raw = max(1.0, lan_max[2] - lan_min[2])
    lan_scale = LANTERN_HEIGHT_CM / lan_h_raw

    # 1) Measure post J-hook lowest cradle vertices (X in [34..42], Y in [-3..3], Z in [226..236])
    hook_x, hook_y, hook_top_z = FALLBACK_HOOK_LOCAL
    hook_src = "analytic_build_yard_props"
    post_verts = extract_mesh_vertices(post_sm)
    if post_verts:
        hook_pts = [p for p in post_verts if 34.0 <= p[0] <= 42.0 and abs(p[1]) <= 3.0 and 226.0 <= p[2] <= 236.0]
        if hook_pts:
            min_z = min(p[2] for p in hook_pts)
            low_band = [p for p in hook_pts if p[2] <= min_z + 1.4]
            if low_band:
                hook_x = sum(p[0] for p in low_band) / len(low_band)
                hook_y = sum(p[1] for p in low_band) / len(low_band)
                hook_top_z = min_z + 1.04
                hook_src = f"lod0_vertices(n={len(hook_pts)},min_z={min_z:.2f})"

    # 2) Orient lantern so narrow body axis (22.5 cm vs 29.04 cm) faces the oak post -> maximum clearance from brace
    lan_cx_raw = 0.5 * (lan_min[0] + lan_max[0])
    lan_cy_raw = 0.5 * (lan_min[1] + lan_max[1])
    lan_yaw_offset = 90.0 if (lan_max[0] - lan_min[0]) > (lan_max[1] - lan_min[1]) else 0.0

    # 3) Forged-iron hanging bail loop (SM_ChainLink01a) geometry:
    #    Long axis is local X; when rotated pitch=90 deg, local X -> world -Z, local Y -> world Y, local Z -> world +X.
    #    Keep loop plane in post Y-Z (perpendicular to post X-Z J-hook) so J-hook threads cleanly through the loop eye!
    ch_size = (float(ch_bb.max.x - ch_bb.min.x), float(ch_bb.max.y - ch_bb.min.y), float(ch_bb.max.z - ch_bb.min.z))
    ch_mid = (
        0.5 * (float(ch_bb.min.x) + float(ch_bb.max.x)),
        0.5 * (float(ch_bb.min.y) + float(ch_bb.max.y)),
        0.5 * (float(ch_bb.min.z) + float(ch_bb.max.z)),
    )
    ch_scale = BAIL_RING_HEIGHT_CM / max(1.0, ch_size[0])
    # After pitch=90: local Y stays Y, local Z maps to X. We want wider loop dimension along Y (perpendicular to X-Z J-hook).
    ch_yaw_offset = 90.0 if ch_size[2] > ch_size[1] else 0.0

    # Bail ring spans [bail_bot, bail_top]: upper inner arch rests cleanly on hook_top_z (~230.52),
    # lower arch locks 3.5 cm solidly into SM_Props_Lantern_02A's conical cap crown!
    bail_top_z_local = hook_top_z + 1.85       # ~232.37 cm (wire ~1.6 cm -> inner top right on hook saddle ~230.7 cm)
    bail_bot_z_local = bail_top_z_local - BAIL_RING_HEIGHT_CM  # ~223.87 cm
    bail_mid_z_local = 0.5 * (bail_top_z_local + bail_bot_z_local)

    # Seat SM_Props_Lantern_02A conical cap apex 3.5 cm up into bottom of bail ring so zero daylight gap exists!
    lantern_top_z_local = bail_bot_z_local + 3.50   # ~227.37 cm
    lantern_bottom_z_local = lantern_top_z_local - LANTERN_HEIGHT_CM  # ~191.37 cm (1.91 m above post plinth)
    # Glass/wick emission center inside SM_Props_Lantern_02A (matches AVillageRoadLamp 0.44*H & stable_lighting 0.46*H)
    light_z_local = lantern_bottom_z_local + 0.45 * LANTERN_HEIGHT_CM  # ~207.57 cm

    return {
        "post_bbox_min": [round(float(post_bb.min.x), 3), round(float(post_bb.min.y), 3), round(float(post_bb.min.z), 3)],
        "post_bbox_max": [round(float(post_bb.max.x), 3), round(float(post_bb.max.y), 3), round(float(post_bb.max.z), 3)],
        "lantern_bbox_min": [round(v, 3) for v in lan_min],
        "lantern_bbox_max": [round(v, 3) for v in lan_max],
        "chain_bbox_size": [round(v, 3) for v in ch_size],
        "chain_mid": [round(v, 3) for v in ch_mid],
        "chain_scale": round(ch_scale, 5),
        "chain_yaw_offset_deg": ch_yaw_offset,
        "lantern_height_cm": LANTERN_HEIGHT_CM,
        "lantern_scale": round(lan_scale, 5),
        "hook_local": [round(hook_x, 3), round(hook_y, 3), round(hook_top_z, 3)],
        "hook_source": hook_src,
        "lan_cx_raw": lan_cx_raw,
        "lan_cy_raw": lan_cy_raw,
        "lan_min_z_raw": lan_min[2],
        "lan_yaw_offset_deg": lan_yaw_offset,
        "bail_z_span_local": [round(bail_bot_z_local, 3), round(bail_top_z_local, 3)],
        "bail_mid_z_local": round(bail_mid_z_local, 3),
        "lantern_top_z_local": round(lantern_top_z_local, 3),
        "lantern_bottom_z_local": round(lantern_bottom_z_local, 3),
        "light_z_local": round(light_z_local, 3),
    }


def fix_actor_lamp_posts(
    actor,
    geom: dict,
    lantern_sm: u.StaticMesh,
    chain_sm: u.StaticMesh,
    iron_mat: u.MaterialInterface,
    wick_mat: u.MaterialInterface,
    ies_profile: u.TextureLightProfile,
    lantern_tag: str,
    extra_tags: list[str],
    intensity: float,
    radius_cm: float,
    max_draw_cm: float,
    spec_scale: float,
) -> dict:
    """Attach SM_Props_Lantern_02A + forged bail ring onto every SM_Stable_YardLampPost hook & align its PointLight."""
    removed = remove_tagged_components(actor, lantern_tag)

    posts = [
        c for c in actor.get_components_by_class(u.StaticMeshComponent)
        if c.static_mesh and c.static_mesh.get_name() == "SM_Stable_YardLampPost"
    ]
    all_lights = list(actor.get_components_by_class(u.PointLightComponent))
    used_lights = set()

    hx_l, hy_l, _ = geom["hook_local"]
    lan_scale = geom["lantern_scale"]
    lan_bot_l = geom["lantern_bottom_z_local"]
    light_z_l = geom["light_z_local"]
    lan_cx = geom["lan_cx_raw"]
    lan_cy = geom["lan_cy_raw"]
    lan_min_z = geom["lan_min_z_raw"]
    lan_yaw_off = geom["lan_yaw_offset_deg"]

    ch_mid = geom["chain_mid"]
    ch_scale = geom["chain_scale"]
    ch_yaw_off = geom["chain_yaw_offset_deg"]
    bail_mid_z_l = geom["bail_mid_z_local"]
    ch_pivot_tf = u.Transform(location=u.Vector(-ch_mid[0], -ch_mid[1], -ch_mid[2]))

    bail_transforms = []
    records = []

    for idx, post in enumerate(posts):
        ploc = post.get_editor_property("relative_location")
        prot = post.get_editor_property("relative_rotation")
        pscl = post.get_editor_property("relative_scale3d")
        px, py, pz = float(ploc.x), float(ploc.y), float(ploc.z)
        pyaw = float(prot.yaw)
        sx, sy, sz = float(pscl.x), float(pscl.y), float(pscl.z)

        rad = math.radians(pyaw)
        ca, sa = math.cos(rad), math.sin(rad)
        hook_ax = px + (hx_l * sx * ca - hy_l * sy * sa)
        hook_ay = py + (hx_l * sx * sa + hy_l * sy * ca)
        bot_az = pz + lan_bot_l * sz
        top_az = pz + geom["lantern_top_z_local"] * sz
        light_az = pz + light_z_l * sz
        bail_az = pz + bail_mid_z_l * sz

        # Find paired PointLightComponent (closest in XY within 75 cm, never matching indoor shelter lights!)
        best_lt = None
        best_d2 = 75.0 * 75.0
        for lt in all_lights:
            if lt in used_lights:
                continue
            ltags = [str(t) for t in lt.get_editor_property("component_tags")]
            if "IronMine.ShelterInterior" in ltags:
                continue
            ll = lt.get_editor_property("relative_location")
            d_post = (float(ll.x) - px) ** 2 + (float(ll.y) - py) ** 2
            d_hook = (float(ll.x) - hook_ax) ** 2 + (float(ll.y) - hook_ay) ** 2
            d2 = min(d_post, d_hook)
            if d2 < best_d2:
                best_d2 = d2
                best_lt = lt

        if best_lt is None:
            raise RuntimeError(f"Could not find paired PointLightComponent for {actor.get_actor_label()}:{post.get_name()}")
        used_lights.add(best_lt)

        old_lt_loc = best_lt.get_editor_property("relative_location")
        old_loc_tuple = [round(float(old_lt_loc.x), 2), round(float(old_lt_loc.y), 2), round(float(old_lt_loc.z), 2)]

        # 1) Create SM_Props_Lantern_02A component beneath the forged bail ring
        lan_comp = add_subobj(actor, u.StaticMeshComponent)
        lan_comp.set_mobility(u.ComponentMobility.STATIC)
        lan_comp.set_static_mesh(lantern_sm)
        lan_comp.set_material(0, wick_mat)

        eff_scale = lan_scale * sz
        pivot_tf = u.Transform(location=u.Vector(-lan_cx, -lan_cy, -lan_min_z))
        target_tf = u.Transform(
            location=u.Vector(hook_ax, hook_ay, bot_az),
            rotation=u.Rotator(pitch=0.0, yaw=pyaw + lan_yaw_off, roll=0.0),
            scale=u.Vector(eff_scale, eff_scale, eff_scale),
        )
        lan_comp.set_relative_transform(u.MathLibrary.compose_transforms(pivot_tf, target_tf), False, True)

        lan_comp.set_cast_shadow(False)
        lan_comp.set_collision_profile_name("NoCollision")
        lan_comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        lan_comp.set_editor_property("generate_overlap_events", False)
        lan_comp.set_editor_property("can_ever_affect_navigation", False)
        lan_comp.set_editor_property("receives_decals", False)
        lan_comp.set_editor_property("visible_in_ray_tracing", False)
        lan_comp.set_editor_property("affect_distance_field_lighting", False)
        lan_comp.set_editor_property("ld_max_draw_distance", LANTERN_CULL_CM)
        lan_tags = [u.Name(t) for t in extra_tags] + [u.Name(lantern_tag)]
        lan_comp.set_editor_property("component_tags", lan_tags)

        # 2) Queue forged-iron hanging bail loop interlocking J-hook saddle & lantern cap crown
        ch_eff = ch_scale * sz
        ch_target = u.Transform(
            location=u.Vector(hook_ax, hook_ay, bail_az),
            rotation=u.Rotator(pitch=90.0, yaw=pyaw + ch_yaw_off, roll=0.0),
            scale=u.Vector(ch_eff, ch_eff, ch_eff),
        )
        bail_transforms.append(u.MathLibrary.compose_transforms(ch_pivot_tf, ch_target))

        # 3) Move paired PointLightComponent into exact lantern glass/wick center & align ue5-lighting-workflow params
        best_lt.set_mobility(u.ComponentMobility.MOVABLE)
        best_lt.set_editor_property("relative_location", u.Vector(hook_ax, hook_ay, light_az))
        best_lt.set_editor_property("relative_rotation", u.Rotator(pitch=-90.0, yaw=pyaw, roll=0.0))
        best_lt.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
        best_lt.set_intensity(float(intensity))
        best_lt.set_editor_property("use_inverse_squared_falloff", False)
        best_lt.set_editor_property("light_falloff_exponent", 8.0)
        best_lt.set_editor_property("attenuation_radius", float(radius_cm))
        best_lt.set_editor_property("source_radius", 28.0)
        best_lt.set_editor_property("soft_source_radius", 50.0)
        best_lt.set_editor_property("inverse_exposure_blend", 0.76)
        best_lt.set_editor_property("specular_scale", float(spec_scale))
        best_lt.set_light_color(u.LinearColor(1.0, 1.0, 1.0, 1.0))
        best_lt.set_editor_property("use_temperature", True)
        best_lt.set_editor_property("temperature", 3250.0)
        best_lt.set_cast_shadows(False)
        best_lt.set_editor_property("cast_volumetric_shadow", False)
        best_lt.set_editor_property("volumetric_scattering_intensity", 0.0)
        best_lt.set_editor_property("max_draw_distance", float(max_draw_cm))
        best_lt.set_editor_property("max_distance_fade_range", 1500.0)
        if ies_profile:
            best_lt.set_ies_texture(ies_profile)
            best_lt.set_editor_property("use_ies_brightness", False)

        lan_mid_z = 0.5 * (bot_az + top_az)
        link_dist_cm = abs(lan_mid_z - light_az)
        if link_dist_cm >= 55.0:
            raise RuntimeError(f"Lantern-to-light link distance {link_dist_cm:.2f} cm >= 55 cm!")

        records.append({
            "index": idx,
            "post_comp": post.get_name(),
            "post_loc": [round(px, 2), round(py, 2), round(pz, 2)],
            "post_yaw_deg": round(pyaw, 2),
            "lantern_comp": lan_comp.get_name(),
            "lantern_xy": [round(hook_ax, 2), round(hook_ay, 2)],
            "lantern_z_span": [round(bot_az, 2), round(top_az, 2)],
            "bail_z_mid": round(bail_az, 2),
            "lantern_yaw_deg": round(pyaw + lan_yaw_off, 2),
            "light_comp": best_lt.get_name(),
            "light_old_loc": old_loc_tuple,
            "light_new_loc": [round(hook_ax, 2), round(hook_ay, 2), round(light_az, 2)],
            "wick_link_dist_cm": round(link_dist_cm, 2),
        })

    # Batch all forged hanging bail rings into 1 single ultra-cheap NoCollision ISM component!
    bail_ism_name = None
    if bail_transforms:
        bail_ism = add_subobj(actor, u.InstancedStaticMeshComponent)
        bail_ism.set_mobility(u.ComponentMobility.STATIC)
        bail_ism.set_static_mesh(chain_sm)
        bail_ism.set_material(0, iron_mat)
        bail_ism.set_cast_shadow(False)
        bail_ism.set_collision_profile_name("NoCollision")
        bail_ism.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        bail_ism.set_editor_property("generate_overlap_events", False)
        bail_ism.set_editor_property("can_ever_affect_navigation", False)
        bail_ism.set_editor_property("receives_decals", False)
        bail_ism.set_editor_property("visible_in_ray_tracing", False)
        bail_ism.set_editor_property("affect_distance_field_lighting", False)
        bail_ism.set_cull_distances(0, int(LANTERN_CULL_CM))
        bail_ism.set_editor_property("component_tags", [u.Name(t) for t in extra_tags] + [u.Name(lantern_tag)])
        bail_ism.add_instances(bail_transforms, False, False, False)
        bail_ism_name = bail_ism.get_name()

    return {
        "actor": actor.get_actor_label(),
        "removed_prior_components": removed,
        "posts_fixed": len(records),
        "bail_ring_ism": bail_ism_name,
        "bail_ring_instances": len(bail_transforms),
        "lamps": records,
    }


def main() -> None:
    BATCH_DIR.mkdir(parents=True, exist_ok=True)

    post_sm = u.load_asset(POST_MESH_PATH)
    lantern_sm = u.load_asset(LANTERN_MESH_PATH)
    chain_sm = u.load_asset(CHAIN_MESH_PATH)
    iron_mat = u.load_asset(IRON_MAT_PATH)
    wick_mat = u.load_asset(WICK_MAT_PATH)
    ies_profile = u.load_asset(IES_PATH)
    if not (post_sm and lantern_sm and chain_sm and iron_mat and wick_mat and ies_profile):
        raise RuntimeError("Missing required lighting assets (post/lantern/chain/iron/wick/ies)")

    geom = measure_hook_and_lantern(post_sm, lantern_sm, chain_sm)
    u.log(f"[IM-LAMP-FIX] Measured geometry: {json.dumps(geom)}")

    receipt = {
        "batch": "IronMine_LampLanternFix_20261223",
        "timestamp_utc": utc_now(),
        "assets_reused": {
            "post_mesh": POST_MESH_PATH,
            "lantern_mesh": LANTERN_MESH_PATH,
            "bail_ring_mesh": CHAIN_MESH_PATH,
            "bail_ring_material": IRON_MAT_PATH,
            "wick_material": WICK_MAT_PATH,
            "ies_profile": IES_PATH,
            "extra_vram_mb": 0.0,
        },
        "geometry": geom,
        "maps": {},
    }

    # 1) Fix 4 yard lamp posts in L_ForestIronMine
    im_backups = backup_pkg(IRON_MINE_MAP, is_map=True)
    im_world = SAVE_UTILS.load_map(IRON_MINE_MAP)
    if not im_world:
        raise RuntimeError(f"Failed loading {IRON_MINE_MAP}")
    im_actor = next(
        (a for a in ACTORS_SUB.get_all_level_actors() if "IronMine.R1" in map(str, a.tags)),
        None,
    )
    if not im_actor:
        raise RuntimeError("Could not find IronMine.R1 actor in L_ForestIronMine")
    im_actor.modify()
    im_rep = fix_actor_lamp_posts(
        im_actor, geom, lantern_sm, chain_sm, iron_mat, wick_mat, ies_profile,
        lantern_tag=TAG_YARD_LANTERN,
        extra_tags=[TAG_RESTORED],
        intensity=2.75,
        radius_cm=1800.0,
        max_draw_cm=7200.0,
        spec_scale=0.12,
    )
    for row in im_rep["lamps"]:
        if row["light_new_loc"][0] < -600.0:
            raise RuntimeError(f"Yard light {row['light_comp']} Rel.X={row['light_new_loc'][0]} < -600 breaks VillageInteriorLighting::IronMine classifier!")

    if not SAVE_UTILS.save_map(im_world, IRON_MINE_MAP):
        raise RuntimeError(f"Failed saving {IRON_MINE_MAP}")
    receipt["maps"]["L_ForestIronMine"] = {
        "package": IRON_MINE_MAP,
        "before": im_backups,
        "after": after_files(IRON_MINE_MAP, is_map=True),
        **im_rep,
    }
    u.log(f"[IM-LAMP-FIX] Saved L_ForestIronMine: fixed {im_rep['posts_fixed']} yard lamp posts.")

    # 2) Fix 7 haul-road lamp posts in L_ForestPathVillage
    vil_backups = backup_pkg(VILLAGE_MAP, is_map=True)
    vil_world = SAVE_UTILS.load_map(VILLAGE_MAP)
    if not vil_world or not LEVEL_SUB.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError(f"Failed loading {VILLAGE_MAP}")
    road_actor = next(
        (a for a in ACTORS_SUB.get_all_level_actors()
         if "IronMine.RoadFixtures" in map(str, a.tags) and a.get_path_name().startswith(VILLAGE_MAP + ".")),
        None,
    )
    if not road_actor:
        raise RuntimeError("Could not find IronMine.RoadFixtures actor in L_ForestPathVillage")
    road_actor.modify()
    road_rep = fix_actor_lamp_posts(
        road_actor, geom, lantern_sm, chain_sm, iron_mat, wick_mat, ies_profile,
        lantern_tag=TAG_ROAD_LANTERN,
        extra_tags=[],
        intensity=2.85,
        radius_cm=1850.0,
        max_draw_cm=7400.0,
        spec_scale=0.12,
    )
    if not SAVE_UTILS.save_map(vil_world, VILLAGE_MAP):
        raise RuntimeError(f"Failed saving {VILLAGE_MAP}")
    receipt["maps"]["L_ForestPathVillage"] = {
        "package": VILLAGE_MAP,
        "before": vil_backups,
        "after": after_files(VILLAGE_MAP, is_map=True),
        **road_rep,
    }
    u.log(f"[IM-LAMP-FIX] Saved L_ForestPathVillage: fixed {road_rep['posts_fixed']} haul-road lamp posts.")

    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    u.log(f"[IM-LAMP-FIX] COMPLETE! Receipt written to {RECEIPT_PATH}")


if __name__ == "__main__":
    main()
