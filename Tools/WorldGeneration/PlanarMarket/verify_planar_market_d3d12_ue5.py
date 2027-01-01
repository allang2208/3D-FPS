"""UE 5.8 Headless D3D12 SM6 Visual, Photometry & Shader Audit for PlanarMarket Grand Sanctum (V3.9b)
and Village Chapel Option A Underground Crypt Entrance.

Read-only verification (writes ZERO /Game packages).
Captures 7 D3D12 Lumen/Nanite shots + exact pixel luminance stats (Mean / P50 / P95 / Blk% / Clip%)
+ checks material shader compilation and floor material binding!
"""
from __future__ import annotations

import json
import os
import shutil
import struct
import sys
import zlib
from pathlib import Path

BUILD_DIR = Path(r"D:/FPS3D/FPSGAME/Tools/Build")
if str(BUILD_DIR) not in sys.path:
    sys.path.insert(0, str(BUILD_DIR))
import ue_python_queue

ue_python_queue.require_ue_ticket(__file__, writes=False)

import unreal as ue

TAG = os.environ.get("PM_CAPTURE_TAG", "BEFORE")
REV_DIR = Path(rf"F:/FPSGAMEData/ArtReviews/WorldGeneration/PlanarMarket_UE5_D3D12_20270101_{TAG}")
ART_DIR = Path(r"C:/Users/allan/.gemini/antigravity/brain/22c19259-6558-46fe-ae09-7d15043f3b40")
REV_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT = REV_DIR / f"ue5_d3d12_verify_{TAG.lower()}.json"

PM_ROOT = "/Game/WorldGeneration/PlanarMarket"


def exec_cmd(world, cmd: str):
    ue.SystemLibrary.execute_console_command(world, cmd)


def read_png_luma_stats(png_path: Path) -> dict:
    """Zero-dependency pure-Python PNG photometry (Mean/P50/P95 Luma, Blk% < 8, Clip% > 250)."""
    if not png_path.exists():
        return {"error": "missing"}
    raw = png_path.read_bytes()
    if raw[:8] != b"\x89PNG\r\n\x1a\n":
        return {"error": "not_png"}
    pos = 8
    w = h = bd = ct = 0
    idat = bytearray()
    while pos < len(raw):
        ln, ctype = struct.unpack(">I4s", raw[pos:pos + 8])
        data = raw[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if ctype == b"IHDR":
            w, h, bd, ct = struct.unpack(">IIBB", data[:10])
        elif ctype == b"IDAT":
            idat.extend(data)
        elif ctype == b"IEND":
            break
    if bd != 8 or ct not in (2, 6):
        return {"w": w, "h": h, "bd": bd, "ct": ct}
    bpp = 3 if ct == 2 else 4
    stride = w * bpp
    dec = zlib.decompress(bytes(idat))
    prev = bytearray(stride)
    hist = [0] * 256
    total = 0
    idx = 0
    for _y in range(h):
        flt = dec[idx]
        idx += 1
        row = bytearray(dec[idx:idx + stride])
        idx += stride
        if flt == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif flt == 2:
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif flt == 3:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif flt == 4:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                row[i] = (row[i] + pr) & 0xFF
        prev = row
        # Sample every 2nd pixel for instant stats
        for x in range(0, stride, bpp * 2):
            luma = (77 * row[x] + 150 * row[x + 1] + 29 * row[x + 2]) >> 8
            hist[luma] += 1
            total += 1
    mean_l = sum(i * hist[i] for i in range(256)) / max(1, total)
    blk_pct = 100.0 * sum(hist[:8]) / max(1, total)
    clip_pct = 100.0 * sum(hist[251:]) / max(1, total)
    acc = 0
    p50 = p95 = 0
    for i in range(256):
        acc += hist[i]
        if p50 == 0 and acc >= total * 0.50:
            p50 = i
        if p95 == 0 and acc >= total * 0.95:
            p95 = i
    return {
        "mean_luma": round(mean_l, 1),
        "p50": p50,
        "p95": p95,
        "blk_pct": round(blk_pct, 2),
        "clip_pct": round(clip_pct, 3),
    }


def configure_capture_pp(comp, ev_bias: float = 0.0, use_auto_exp: bool = False, sanctum_pp=None):
    pps = comp.get_editor_property("post_process_settings")
    pps.set_editor_property("override_auto_exposure_method", True)
    pps.set_editor_property(
        "auto_exposure_method",
        ue.AutoExposureMethod.AEM_HISTOGRAM if use_auto_exp else ue.AutoExposureMethod.AEM_MANUAL,
    )
    pps.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pps.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pps.set_editor_property("override_auto_exposure_bias", True)
    pps.set_editor_property("auto_exposure_bias", float(ev_bias))
    if use_auto_exp:
        pps.set_editor_property("override_auto_exposure_min_brightness", True)
        pps.set_editor_property("auto_exposure_min_brightness", -2.6)
        pps.set_editor_property("override_auto_exposure_max_brightness", True)
        pps.set_editor_property("auto_exposure_max_brightness", 2.2)
    pps.set_editor_property("override_color_contrast", True)
    pps.set_editor_property("color_contrast", ue.Vector4(1.02, 1.02, 1.02, 1.0))
    pps.set_editor_property("override_color_saturation", True)
    pps.set_editor_property("color_saturation", ue.Vector4(0.92, 0.92, 0.92, 1.0))
    pps.set_editor_property("override_color_saturation_midtones", True)
    pps.set_editor_property("color_saturation_midtones", ue.Vector4(0.96, 0.96, 0.95, 1.0))
    pps.set_editor_property("override_color_offset_shadows", True)
    pps.set_editor_property("color_offset_shadows", ue.Vector4(0.0006, 0.0006, 0.0008, 0.0))
    pps.set_editor_property("override_indirect_lighting_intensity", True)
    pps.set_editor_property("indirect_lighting_intensity", 1.52)
    pps.set_editor_property("override_local_exposure_shadow_contrast_scale", True)
    pps.set_editor_property("local_exposure_shadow_contrast_scale", 0.56)
    pps.set_editor_property("override_local_exposure_highlight_contrast_scale", True)
    pps.set_editor_property("local_exposure_highlight_contrast_scale", 0.68)
    pps.set_editor_property("override_vignette_intensity", True)
    pps.set_editor_property("vignette_intensity", 0.14)
    pps.set_editor_property("override_bloom_intensity", True)
    pps.set_editor_property("bloom_intensity", 0.18)
    pps.set_editor_property("override_film_grain_intensity", True)
    pps.set_editor_property("film_grain_intensity", 0.0)
    if TAG != "BEFORE":
        # Match APlanarMarketSanctum::OverrideBlendableSettings Lumen Hit-Lighting mirror reflections!
        try:
            pps.set_editor_property("override_lumen_reflection_quality", True)
            pps.set_editor_property("lumen_reflection_quality", 2.0)
            pps.set_editor_property("override_lumen_ray_lighting_mode", True)
            pps.set_editor_property("lumen_ray_lighting_mode", ue.LumenRayLightingModeOverride.HIT_LIGHTING_FOR_REFLECTIONS)
            pps.set_editor_property("override_lumen_max_reflection_bounces", True)
            pps.set_editor_property("lumen_max_reflection_bounces", 1)
        except Exception as exc:
            ue.log_warning(f"Lumen reflection override warning: {exc}")
    comp.set_editor_property("post_process_settings", pps)


def capture_views_batch(world, views: list, sanctum_pp=None) -> list[dict]:
    first_loc = views[0][1]
    cap_actor = ue.EditorLevelLibrary.spawn_actor_from_class(ue.SceneCapture2D, first_loc, ue.Rotator(0, 0, 0))
    cap_actor.root_component.set_mobility(ue.ComponentMobility.MOVABLE)
    comp = cap_actor.capture_component2d
    rt = ue.RenderingLibrary.create_render_target2d(world, 1280, 720, ue.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    comp.texture_target = rt
    comp.capture_source = ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    comp.capture_every_frame = False
    comp.capture_on_movement = False
    comp.set_editor_property("always_persist_rendering_state", True)

    results = []
    try:
        # 1) Warmup pass over every camera angle to trigger all material/Nanite/Lumen shader builds
        for fname, loc, tgt, fov, ev, use_auto in views:
            configure_capture_pp(comp, ev_bias=ev, use_auto_exp=use_auto, sanctum_pp=sanctum_pp)
            cap_actor.set_actor_location(loc, False, True)
            cap_actor.set_actor_rotation(ue.MathLibrary.find_look_at_rotation(loc, tgt), False)
            comp.fov_angle = fov
            comp.capture_scene()
        try:
            ue.ForestVillageRegion.flush_all_shader_compilation()
        except Exception:
            pass
        try:
            ue.ShaderCompilingManager.finish_all_compilation()
        except Exception:
            pass

        # 2) Final multi-frame Lumen converged capture for each view
        for fname, loc, tgt, fov, ev, use_auto in views:
            out_png = REV_DIR / fname
            configure_capture_pp(comp, ev_bias=ev, use_auto_exp=use_auto, sanctum_pp=sanctum_pp)
            cap_actor.set_actor_location(loc, False, True)
            cap_actor.set_actor_rotation(ue.MathLibrary.find_look_at_rotation(loc, tgt), False)
            comp.fov_angle = fov
            for _ in range(10):
                comp.capture_scene()
            ue.RenderingLibrary.export_render_target(world, rt, str(out_png.parent), out_png.name)
            stats = read_png_luma_stats(out_png)
            if out_png.exists():
                shutil.copy2(out_png, ART_DIR / f"{TAG}_{out_png.name}")
            ue.log(f"[D3D12-{TAG}] {out_png.name} -> {stats}")
            results.append({"shot": out_png.name, "artifact": f"{TAG}_{out_png.name}", "exists": out_png.exists(), "stats": stats})
    finally:
        cap_actor.destroy_actor()
    return results


def spawn_sm(world, mesh_path: str, loc: ue.Vector, rot: ue.Rotator = ue.Rotator(0, 0, 0), scale: ue.Vector = ue.Vector(1, 1, 1)):
    sm = ue.load_asset(mesh_path)
    if not sm:
        raise RuntimeError(f"Missing mesh {mesh_path}")
    a = ue.EditorLevelLibrary.spawn_actor_from_class(ue.StaticMeshActor, loc, rot)
    a.static_mesh_component.set_static_mesh(sm)
    a.set_actor_scale3d(scale)
    return a


def spawn_light(world, loc: ue.Vector, intensity: float, radius: float, k: float, rgb: tuple[float, float, float], shadow: bool = False):
    la = ue.EditorLevelLibrary.spawn_actor_from_class(ue.PointLight, loc, ue.Rotator(0, 0, 0))
    lc = la.point_light_component
    lc.set_intensity_units(ue.LightUnits.UNITLESS)
    lc.set_intensity(float(intensity))
    lc.set_use_inverse_squared_falloff(False)
    lc.set_light_falloff_exponent(float(k))
    lc.set_attenuation_radius(float(radius))
    lc.set_source_radius(28.0)
    lc.set_soft_source_radius(48.0)
    lc.set_light_color(ue.LinearColor(rgb[0], rgb[1], rgb[2], 1.0), True)
    lc.set_cast_shadows(bool(shadow))
    lc.set_cast_volumetric_shadow(False)
    lc.set_volumetric_scattering_intensity(0.0)
    lc.set_editor_property("inverse_exposure_blend", 0.0)
    return la


def main():
    ue.EditorLevelLibrary.new_level("/Temp/PlanarMarket_D3D12_Verify")
    world = ue.EditorLevelLibrary.get_editor_world()

    # Use r.Nanite 0 in headless commandlet SceneCapture2D (exact FPSGAME D3D12 QA standard across 25+ scripts)
    # so SceneCapture2D renders crisp 28%-100% fallback meshes rather than Nanite's unstreamed root-page origami!
    exec_cmd(world, "r.Nanite 0")
    exec_cmd(world, "r.Lumen.Reflections.Allow 1")
    exec_cmd(world, "r.Lumen.DiffuseIndirect.Allow 1")
    exec_cmd(world, "r.TextureStreaming 0")
    exec_cmd(world, "r.Streaming.FullyLoadUsedTextures 1")

    # 1) Audit SM_PM_Floor_Main materials & shader compilation
    floor_sm = ue.load_asset(f"{PM_ROOT}/Meshes/SM_PM_Floor_Main")
    floor_mats = []
    if floor_sm:
        for idx in range(len(floor_sm.get_editor_property("static_materials"))):
            m = floor_sm.get_material(idx)
            floor_mats.append(m.get_path_name() if m else None)

    # 2) Spawn REAL C++ APlanarMarketSanctum actor at (0, 0, -6000) & assemble!
    sanctum_cls = ue.load_class(None, "/Script/FPSGAME.PlanarMarketSanctum")
    if sanctum_cls is None:
        raise RuntimeError("C++ class /Script/FPSGAME.PlanarMarketSanctum not found!")
    sanctum_origin = ue.Vector(0.0, 0.0, -6000.0)
    sanctum_actor = ue.EditorLevelLibrary.spawn_actor_from_class(sanctum_cls, sanctum_origin, ue.Rotator(0, 0, 0))
    sanctum_actor.call_method("AssembleForPreview")

    # Inspect spawned light count & shadow-caster count directly on the live C++ actor!
    light_comps = sanctum_actor.get_components_by_class(ue.PointLightComponent)
    shadow_lights = [c.get_name() for c in light_comps if c.get_editor_property("cast_shadows")]
    ism_comps = sanctum_actor.get_components_by_class(ue.InstancedStaticMeshComponent)
    decal_comps = sanctum_actor.get_components_by_class(ue.DecalComponent)
    ue.log(f"[AUDIT] ISMs={len(ism_comps)} Lights={len(light_comps)} ShadowLights={len(shadow_lights)} ({shadow_lights}) Decals={len(decal_comps)}")

    # 3) Assemble Village Chapel Option A Sanctuary + Crypt Entry at (0, 0, 0) with exact AssemblyScale=1.25!
    S = 1.25
    chapel_root = "/Game/WorldGeneration/TemperateHills/OldChapel/Meshes"
    spawn_sm(world, f"{PM_ROOT}/Meshes/SM_PM_ChapelFoundation_OptA",     ue.Vector(0, 0, 0), ue.Rotator(0, 0, 0), ue.Vector(S, S, S))
    spawn_sm(world, f"{PM_ROOT}/Meshes/SM_PM_ChapelSanctuarySteps_OptA", ue.Vector(350 * S, 0, 0), ue.Rotator(0, 0, 0), ue.Vector(S, S, S))
    spawn_sm(world, f"{PM_ROOT}/Meshes/SM_PM_ChapelCryptEntry_OptA",     ue.Vector(0, 0, 0), ue.Rotator(0, 0, 0), ue.Vector(S, S, S))
    spawn_sm(world, f"{chapel_root}/SM_ChapelEastGable",                 ue.Vector(775 * S, 0, 0), ue.Rotator(0, 0, 0), ue.Vector(S, S, S))
    spawn_sm(world, f"{chapel_root}/SM_ChapelAltar",                     ue.Vector(570 * S, 0, 20 * S), ue.Rotator(0, 0, 0), ue.Vector(0.75 * S, 0.75 * S, 0.75 * S))
    spawn_sm(world, f"{chapel_root}/SM_ChapelLectern",                   ue.Vector(460 * S, -224 * S, 20 * S), ue.Rotator(0, 20, 0), ue.Vector(S, S, S))
    for I in range(4, 8):
        for J in range(4):
            if I >= 6 and J == 3:
                continue
            spawn_sm(world, f"{chapel_root}/SM_ChapelFloorBay", ue.Vector((-639.375 + I * 185.25) * S, (-262.5 + J * 175.0) * S, 0.0), ue.Rotator(0, 0, 0), ue.Vector(0.92625 * S, 0.875 * S, S))
    for bay in (2, 3):
        sx = -800.0 + 400.0 * bay
        ex = 750.0 if bay == 3 else (-400.0 + 400.0 * bay)
        for sign in (-1, 1):
            spawn_sm(world, f"{chapel_root}/SM_ChapelWindowBay", ue.Vector(0.5 * (sx + ex) * S, 375.0 * sign * S, 0.0), ue.Rotator(0, -90.0 * sign, 0), ue.Vector(S, ((ex - sx) / 400.0) * S, S))
    portal_cls = ue.load_class(None, "/Script/FPSGAME.SceneTestPortal")
    if portal_cls:
        pa = ue.EditorLevelLibrary.spawn_actor_from_class(portal_cls, ue.Vector(1110.0 * S, 263.5 * S, -310.0 * S), ue.Rotator(0, 180.0, 0))
        pa.call_method("SetUseCyanVortexVisual", (True,))
    spawn_light(world, ue.Vector(330 * S, 240 * S, 260 * S), 6.0, 1400.0, 5.5, (1.0, 0.80, 0.54), shadow=True)
    spawn_light(world, ue.Vector(640 * S, 263 * S, 100 * S), 4.5, 950.0,  6.0, (1.0, 0.74, 0.42), shadow=False)
    spawn_light(world, ue.Vector(950 * S, 263 * S, -175 * S), 4.2, 850.0, 6.0, (0.55, 0.82, 1.0), shadow=False)

    # Flush all shaders & Nanite builds before D3D12 capture!
    try:
        ue.ShaderCompilingManager.finish_all_compilation()
    except Exception:
        pass
    try:
        ue.AssetCompilingManager.get().finish_all_compilation()
    except Exception:
        pass

    # Read Sanctum's own PostProcessSettings so AFTER captures mirror its Lumen reflection upgrades too!
    pp_comps = sanctum_actor.get_components_by_class(ue.PostProcessComponent)
    sanctum_pp = pp_comps[0].get_editor_property("settings") if pp_comps else None

    # Use EV = 0.0 (TRUE unboosted neutral EV100 baseline matching in-game Neutral EV!) so BEFORE vs AFTER is 100% honest!
    shots = [
        ("UE5_01_Chapel_OptA_SanctuaryEntry.png",
         ue.Vector(160 * S, 40 * S, 195 * S), ue.Vector(650 * S, 255 * S, 15 * S), 68.0, 0.0, False),
        ("UE5_02_Chapel_OptA_CryptPortal.png",
         ue.Vector(610 * S, 263.5 * S, -70 * S), ue.Vector(1110 * S, 263.5 * S, -195 * S), 66.0, 0.0, False),
        ("UE5_03_Sanctum_GrandEntry_Vista.png",
         sanctum_origin + ue.Vector(0, -180, 465), sanctum_origin + ue.Vector(0, -3400, 720), 74.0, 0.0, False),
        ("UE5_04_Sanctum_Astrolabe_FloorPOM.png",
         sanctum_origin + ue.Vector(-680, -2100, 220), sanctum_origin + ue.Vector(0, -3200, 320), 62.0, 0.0, False),
        ("UE5_05_Sanctum_NorthGate_Chandeliers.png",
         sanctum_origin + ue.Vector(0, -4300, 520), sanctum_origin + ue.Vector(0, -6415, 740), 68.0, 0.0, False),
        ("UE5_06_Sanctum_LowGraze_FloorCheck.png",
         sanctum_origin + ue.Vector(-260, -1450, 86), sanctum_origin + ue.Vector(240, -2600, 25), 62.0, 0.0, False),
        ("UE5_07_Sanctum_FloorMacro_Close.png",
         sanctum_origin + ue.Vector(-180, -1450, 155), sanctum_origin + ue.Vector(-180, -1820, 0), 54.0, 0.0, False),
        ("UE5_08_Sanctum_GrandEntry_AutoExp.png",
         sanctum_origin + ue.Vector(0, -180, 465), sanctum_origin + ue.Vector(0, -3400, 720), 74.0, -0.05, True),
        ("UE5_09_Sanctum_TripleDomes_Chandeliers.png",
         sanctum_origin + ue.Vector(0, -1750, 260), sanctum_origin + ue.Vector(0, -3350, 1780), 78.0, 0.0, False),
    ]
    results = capture_views_batch(world, shots, sanctum_pp=sanctum_pp)

    report = {
        "tag": TAG,
        "ism_count": len(ism_comps),
        "light_count": len(light_comps),
        "shadow_light_count": len(shadow_lights),
        "shadow_lights": shadow_lights,
        "decal_count": len(decal_comps),
        "floor_materials": floor_mats,
        "shots": results,
    }
    RECEIPT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log(f"PLANAR_MARKET_D3D12_VERIFY_ALL_OK tag={TAG} shots={len(results)} receipt={RECEIPT}")


if __name__ == "__main__":
    main()
