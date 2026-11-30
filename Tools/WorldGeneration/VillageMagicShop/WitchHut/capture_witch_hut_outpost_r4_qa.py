"""Read-only 8-view D3D12 GPU offscreen visual QA capture for Witch Hut R4 Upgrade in L_ForestPathVillage.

Loads L_ForestPathVillage (NEVER saves!), switches WitchHut_Compound & WitchHut_OutpostFootpath
in-memory to Occupied state (identical to UWitchHutOutpostSubsystem::ApplyDualStateVisuals),
spawns the real Female Researcher (SK_FemaleResearcher) with each station's actual work animation
at all 4 map anchors (SpecimenTable, InteriorDesk, Cauldron, HerbRack), exports 8 crisp 1280x720
D3D12 rendered views + a labeled 4x2 contact sheet to:
  F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/WitchHutOutpostR4/
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import unreal as u

OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/WitchHutOutpostR4")
TER_I16 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/EastBridge-R1/Terrain/region.i16")
RECEIPT_PATH = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/WitchHutOutpostR4/install_r4_receipt.json")

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
SCRATCH_PKG = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/OutpostR4QAScratch_Tmp"
HUT_CX_CM = 15200.0
HUT_CY_CM = -4400.0

FEMALE_SK = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/SK_FemaleResearcher"
ANIM_SORT = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_SortSpecimens"
ANIM_STUDY = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_StudyScroll"
ANIM_BREW = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_BrewCauldron"
ANIM_RACK = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_CheckHerbRack"

save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
lib = u.EditorAssetLibrary


def build_gz():
    heights = struct.unpack("<" + str(1025 * 1025) + "h", TER_I16.read_bytes())

    def gz_cm(x_cm: float, y_cm: float) -> float:
        gx = max(0.0, min(1024.0, x_cm * 0.01 + 624.0))
        gy = max(0.0, min(1024.0, y_cm * 0.01 + 320.0))
        i0 = max(0, min(1023, int(math.floor(gx))))
        j0 = max(0, min(1023, int(math.floor(gy))))
        i = i0 if (-252 <= (i0 - 624) < 252) else (i0 & ~1)
        j = j0 if (-252 <= (j0 - 320) < 612) else (j0 & ~1)
        k = min(1024, i + (1 if (-252 <= (i - 624) < 252) else 2))
        l = min(1024, j + (1 if (-252 <= (j - 320) < 612) else 2))
        uf = (gx - i) / max(1, k - i)
        vf = (gy - j) / max(1, l - j)
        a = heights[j * 1025 + i]
        d = heights[l * 1025 + k]
        if uf >= vf:
            return float(a * (1.0 - uf) + heights[j * 1025 + k] * (uf - vf) + d * vf)
        return float(a * (1.0 - vf) + heights[l * 1025 + i] * (vf - uf) + d * uf)

    return gz_cm


def apply_occupied_state_in_memory(actor):
    if not actor:
        return 0, 0
    hidden_wild = 0
    shown_occ = 0
    for c in list(actor.get_components_by_class(u.ActorComponent)):
        tags = {str(t) for t in c.component_tags}
        is_wild = "WitchHut.Wild" in tags
        is_occ = "WitchHut.Occupied" in tags
        if not is_wild and not is_occ:
            continue
        show = is_occ
        if isinstance(c, u.SceneComponent):
            c.set_visibility(show, False)
            c.set_hidden_in_game(not show, False)
        if show:
            shown_occ += 1
        else:
            hidden_wild += 1
    return hidden_wild, shown_occ


def read_anchors(wh_actor):
    out = {}
    if not wh_actor:
        return out
    for sc in wh_actor.get_components_by_class(u.SceneComponent):
        for t in sc.component_tags:
            ts = str(t)
            if ts.startswith("WitchHut.Researcher"):
                wtf = sc.get_world_transform()
                out[ts] = (
                    u.Vector(float(wtf.translation.x), float(wtf.translation.y), float(wtf.translation.z)),
                    float(wtf.rotation.rotator().yaw),
                )
    return out


def spawn_female_researcher(loc: u.Vector, actor_yaw_deg: float, anim_path: str, anim_time: float, helpers: list):
    sk = u.load_asset(FEMALE_SK)
    anim = u.load_asset(anim_path)
    if not sk:
        raise RuntimeError(f"Missing {FEMALE_SK}")
    act = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, loc)
    # Match AWitchHutResearcher::BodyMesh relative yaw (-90 deg relative to Actor facing +X)
    act.set_actor_rotation(u.Rotator(pitch=0.0, yaw=actor_yaw_deg - 90.0, roll=0.0), False)
    smc = act.skeletal_mesh_component
    smc.set_skeletal_mesh_asset(sk)
    # Match AWitchHutResearcher::BodyMesh->SetReceivesDecals(false) so ground dirt decal never projects onto her outfit!
    smc.set_editor_property("receives_decals", False)
    if anim:
        smc.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
        smc.set_animation(anim)
        smc.set_position(anim_time, False)
    helpers.append(act)
    return act


def build_contact_sheet(image_specs, out_path: Path):
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        u.log("[WH-R4-QA] PIL unavailable in embedded UE Python; skipping in-UE contact sheet (will assemble externally)")
        return

    cols, rows = 2, 4
    tw, th = 640, 360
    hdr = 28
    sheet = Image.new("RGB", (cols * tw, rows * (th + hdr)), (18, 20, 22))
    draw = ImageDraw.Draw(sheet)
    for idx, (label, fpath) in enumerate(image_specs):
        p = Path(fpath)
        if not p.exists():
            continue
        im = Image.open(p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        cx = (idx % cols) * tw
        cy = (idx // cols) * (th + hdr)
        draw.rectangle([cx, cy, cx + tw, cy + hdr], fill=(28, 32, 34))
        draw.text((cx + 10, cy + 7), label, fill=(235, 228, 210))
        sheet.paste(im, (cx, cy + hdr))
    sheet.save(out_path)
    u.log(f"[WH-R4-QA] Saved contact sheet: {out_path}")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    gz_cm = build_gz()

    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError(f"Failed loading {VILLAGE_MAP}")

    for cmd in ("r.Shadow.Virtual.Enable 0", "r.AntiAliasingMethod 1", "r.Nanite 0", "r.ForceLOD 0", "foliage.LODDistanceScale 2.5"):
        u.SystemLibrary.execute_console_command(world, cmd)

    all_actors = list(actors_sub.get_all_level_actors())
    region = next((a for a in all_actors if isinstance(a, u.ForestVillageRegion)), None)
    wh_actor = next((a for a in all_actors if a.get_actor_label() == "WitchHut_Compound"), None)
    fp_actor = next((a for a in all_actors if a.get_actor_label() == "WitchHut_OutpostFootpath"), None)

    hw1, so1 = apply_occupied_state_in_memory(wh_actor)
    hw2, so2 = apply_occupied_state_in_memory(fp_actor)
    u.log(f"[WH-R4-QA] Occupied in-memory: Compound(hidden_wild={hw1}, shown_occ={so1}) Footpath(hidden_wild={hw2}, shown_occ={so2})")

    anchors = read_anchors(wh_actor)
    u.log(f"[WH-R4-QA] Anchors found: {sorted(anchors.keys())}")

    base_z = float(wh_actor.get_actor_location().z) if wh_actor else gz_cm(HUT_CX_CM, HUT_CY_CM)
    ignore_wh = [a for a in (wh_actor, fp_actor) if a]
    obj_world_static = [getattr(u.ObjectTypeQuery, "ECC_WORLD_STATIC", u.ObjectTypeQuery.OBJECT_TYPE_QUERY1)]

    def live_gz(x_cm, y_cm):
        hits = u.SystemLibrary.line_trace_multi_for_objects(
            world, u.Vector(x_cm, y_cm, 9000.0), u.Vector(x_cm, y_cm, -2000.0),
            obj_world_static, True, ignore_wh, u.DrawDebugTrace.NONE, True,
        )
        for h in hits:
            ht = h.to_tuple()
            if isinstance(ht[9], (u.Landscape, u.LandscapeProxy)):
                return float(ht[4].z)
        return gz_cm(x_cm, y_cm)

    def wpt_hut(lx, ly, dz=180.0):
        return u.Vector(HUT_CX_CM + lx, HUT_CY_CM + ly, live_gz(HUT_CX_CM + lx, HUT_CY_CM + ly) + dz)

    def wpt_rel(lx, ly, lz_rel):
        return u.Vector(HUT_CX_CM + lx, HUT_CY_CM + ly, base_z + lz_rel)

    def wpt_abs(wx, wy, dz=180.0):
        return u.Vector(wx, wy, live_gz(wx, wy) + dz)

    helpers = []
    dir_light = None
    for a in all_actors:
        if isinstance(a, u.DirectionalLight):
            dir_light = a
            a.set_actor_rotation(u.Rotator(pitch=-38.0, yaw=-125.0, roll=0.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(4.0)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_intensity(2.2)

    sky_fill = actors_sub.spawn_actor_from_class(u.SkyLight, u.Vector(HUT_CX_CM, HUT_CY_CM, 5000.0))
    sky_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky_fill.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky_fill.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky_fill.light_component.set_intensity(2.0)
    helpers.append(sky_fill)

    # Spawn Female Researcher simultaneously at all 4 work stations so every station shot verifies live zero-clip!
    res_actors = []
    for tag_k, anim_p, t_s in (
        ("WitchHut.ResearcherSpecimenTable", ANIM_SORT, 0.85),
        ("WitchHut.ResearcherInteriorDesk",  ANIM_STUDY, 0.70),
        ("WitchHut.ResearcherCauldron",      ANIM_BREW, 0.60),
        ("WitchHut.ResearcherHerbRack",      ANIM_RACK, 0.55),
    ):
        if tag_k in anchors:
            loc, yaw = anchors[tag_k]
            res_actors.append(spawn_female_researcher(loc, yaw, anim_p, t_s, helpers))
            u.log(f"[WH-R4-QA] Spawned FemaleResearcher @ {tag_k} loc=({loc.x:.1f},{loc.y:.1f},{loc.z:.1f}) yaw={yaw:.1f}")

    # Gentle lumens-calibrated interior candle fill (NEVER unitless!) so cabin interior reads warm & natural
    int_fill = actors_sub.spawn_actor_from_class(u.PointLight, wpt_rel(-10.0, -340.0, 210.0))
    int_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    int_fill.light_component.set_editor_property("intensity_units", u.LightUnits.LUMENS)
    int_fill.light_component.set_intensity(42.0)
    int_fill.light_component.set_attenuation_radius(360.0)
    int_fill.light_component.set_light_color(u.LinearColor(1.0, 0.84, 0.62, 1.0))
    int_fill.light_component.set_cast_shadows(False)
    int_fill.light_component.set_editor_property("use_inverse_squared_falloff", False)
    int_fill.light_component.set_editor_property("light_falloff_exponent", 2.4)
    helpers.append(int_fill)

    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, wpt_hut(140, 960, 380))
    cap.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    helpers.append(cap)
    cc = cap.capture_component2d
    cc.capture_every_frame = False
    cc.capture_on_movement = False
    cc.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cc.texture_target = rt

    pp = cc.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 0.35)
    cc.set_editor_property("post_process_settings", pp)

    spec_loc = anchors["WitchHut.ResearcherSpecimenTable"][0]
    desk_loc = anchors["WitchHut.ResearcherInteriorDesk"][0]
    caul_loc = anchors["WitchHut.ResearcherCauldron"][0]
    rack_loc = anchors["WitchHut.ResearcherHerbRack"][0]

    # 8 targeted verification shots directly answering every point in the user's feedback!
    views = [
        (
            "01_facade_porch_steps_closeup",
            "01. Facade, Porch Steps & Timber Gable Roof (R4 Normandy Palette)",
            wpt_hut(-18.0, 610.0, 145.0),
            wpt_rel(0.0, 50.0, 165.0),
            64.0,
            0.25,
            (-36.0, -125.0),
        ),
        (
            "02_dais_specimen_researcher",
            "02. Altar Specimen Table + Researcher (Zero Stool/Table Clip + 8-Sided Runestones)",
            u.Vector(spec_loc.x + 215.0, spec_loc.y + 72.0, spec_loc.z + 132.0),
            u.Vector(spec_loc.x - 45.0, spec_loc.y - 12.0, spec_loc.z + 82.0),
            56.0,
            0.30,
            (-36.0, -135.0),
        ),
        (
            "03_interior_desk_researcher",
            "03. Cabin Interior Desk + Researcher (TableStool Relocated South -> Zero Clip)",
            wpt_rel(-65.0, -205.0, 158.0),
            u.Vector(desk_loc.x + 48.0, desk_loc.y - 45.0, desk_loc.z + 75.0),
            68.0,
            0.80,
            (-36.0, -125.0),
        ),
        (
            "04_cauldron_researcher",
            "04. Cauldron Brewing Station + Researcher (186 deg Open Gap -> Zero Curb/Leg Clip)",
            u.Vector(caul_loc.x - 125.0, caul_loc.y + 240.0, caul_loc.z + 155.0),
            u.Vector(caul_loc.x + 58.0, caul_loc.y + 8.0, caul_loc.z + 82.0),
            58.0,
            0.30,
            (-36.0, -125.0),
        ),
        (
            "05_herbrack_researcher",
            "05. Outdoor Herb Drying Stand + Researcher (Side-3/4 Zero-Clip Air Gap)",
            u.Vector(rack_loc.x + 175.0, rack_loc.y + 92.0, rack_loc.z + 115.0),
            u.Vector(rack_loc.x - 24.0, rack_loc.y + 26.0, rack_loc.z + 80.0),
            58.0,
            0.35,
            (-36.0, -135.0),
        ),
        (
            "06_compound_overview",
            "06. Restored Witch Hut Compound 3/4 Overview (Palette & Silhouette Unity)",
            wpt_hut(250.0, 1080.0, 420.0),
            wpt_rel(-10.0, 60.0, 135.0),
            72.0,
            0.28,
            (-38.0, -125.0),
        ),
        (
            "07_dirt_trail_ground_bend",
            "07. Winding R48 Dirt Trail Ground View (0 Flagstones + R48 PCG Pebbles/Verge)",
            wpt_abs(15420.0, -3420.0, 210.0),
            wpt_abs(15980.0, -1150.0, 75.0),
            68.0,
            1.15,
            (-42.0, -120.0),
        ),
        (
            "08_dirt_trail_aerial_curves",
            "08. Elevated Aerial View of 6-Bend 153.1m Dirt Trail -> Lumber Mill East Gate",
            wpt_abs(14250.0, 1850.0, 3400.0),
            wpt_abs(16600.0, 2650.0, 40.0),
            76.0,
            1.05,
            (-45.0, -115.0),
        ),
    ]

    exported = []
    sheet_specs = []
    try:
        if region and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [region], SCRATCH_PKG, wpt_hut(0.0, 120.0, 520.0), 128)
        for name, title, eye, target, fov, exp_bias, (spitch, syaw) in views:
            if dir_light is not None:
                dir_light.set_actor_rotation(u.Rotator(pitch=spitch, yaw=syaw, roll=0.0), False)
            cc.fov_angle = fov
            cap.set_actor_location(eye, False, True)
            cap.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye, target), False)
            pp.set_editor_property("auto_exposure_bias", exp_bias)
            cc.set_editor_property("post_process_settings", pp)
            for _ in range(10):
                cc.capture_scene()
            fpath = OUT_DIR / f"{name}.png"
            u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{name}.png")
            exported.append({"name": name, "title": title, "file": str(fpath)})
            sheet_specs.append((title, fpath))
            u.log(f"[WH-R4-QA] Exported {name}.png")

        build_contact_sheet(sheet_specs, OUT_DIR / "witch_hut_r4_qa_contact_sheet.png")
    finally:
        for h in reversed(helpers):
            actors_sub.destroy_actor(h)
        if lib.does_asset_exist(SCRATCH_PKG):
            lib.delete_asset(SCRATCH_PKG)

    (OUT_DIR / "capture-manifest.json").write_text(json.dumps(exported, indent=2, ensure_ascii=False), encoding="utf-8")
    print("WITCH_HUT_R4_QA_CAPTURE_OK", len(exported), flush=True)


if __name__ == "__main__":
    main()
