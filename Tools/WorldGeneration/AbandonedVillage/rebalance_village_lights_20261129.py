"""Rebalance L_AbandonedVillage interior & yard point lights to the soft wide Unitless profile (2026-11-29).

Backs up L_AbandonedVillage.umap and ShopLighting emissive materials before saving,
updates all active village interior/yard lights with non-glaring soft falloff and wider reach,
neutralizes legacy untagged retired lights on Gunshop/MagicShop, and writes a JSON receipt.
"""
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import unreal as u

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from author_staff_lamp_surfaces import FOLDER, retune_saved_surfaces

LEVEL = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
AUTHORED_TAG = "VillageInterior.AuthoredSoft"
WARM_NEUTRAL = u.LinearColor(1.0, 0.84, 0.62, 1.0)
GUNSHOP_WARM = u.LinearColor(1.0, 0.85, 0.66, 1.0)
MAGIC_WARM = u.LinearColor(1.0, 0.84, 0.64, 1.0)
STABLE_YARD_WARM = u.LinearColor(1.0, 0.83, 0.60, 1.0)
BOUNCE_COOL = u.LinearColor(0.88, 0.90, 0.94, 1.0)
OVEN_WARM = u.LinearColor(1.0, 0.62, 0.28, 1.0)
HEARTH_WARM = u.LinearColor(1.0, 0.56, 0.26, 1.0)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot(file_path: Path, content_root: Path, base_dir: Path) -> Path:
    target = base_dir / "Content" / file_path.relative_to(content_root)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(file_path, target)
    return target


def add_tag(comp, tag_str: str):
    tags = [str(t) for t in comp.component_tags]
    if tag_str not in tags:
        tags.append(tag_str)
        comp.component_tags = tags


def apply_soft_light(
    light,
    *,
    intensity: float,
    radius_cm: float,
    color,
    falloff_exp: float = 2.4,
    source_radius: float = 28.0,
    soft_source_radius: float = 48.0,
    specular_scale: float = 0.35,
    inv_exposure_blend: float = 1.0,
    max_draw_dist: float = 3200.0,
    fade_range: float = 600.0,
    mark_authored: bool = True,
):
    light.modify()
    light.set_editor_property("use_inverse_squared_falloff", False)
    light.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
    light.set_editor_property("light_falloff_exponent", float(falloff_exp))
    light.set_editor_property("inverse_exposure_blend", float(inv_exposure_blend))
    light.set_intensity(float(intensity))
    light.set_attenuation_radius(float(radius_cm))
    light.set_editor_property("use_temperature", False)
    light.set_light_color(color)
    light.set_source_radius(float(source_radius))
    light.set_soft_source_radius(float(soft_source_radius))
    light.set_editor_property("source_length", 0.0)
    light.set_specular_scale(float(specular_scale))
    light.set_cast_shadows(False)
    light.set_editor_property("volumetric_scattering_intensity", 0.0)
    light.set_editor_property("max_draw_distance", float(max_draw_dist))
    light.set_editor_property("max_distance_fade_range", float(fade_range))
    if mark_authored:
        add_tag(light, AUTHORED_TAG)


def main():
    out_dir = Path(os.environ.get(
        "VILLAGE_LIGHTING_BATCH",
        "F:/FPSGAMEData/ArtProduction/VillageLighting/Pass20261129",
    ))
    before_dir = out_dir / "Before"
    saved_dir = out_dir / "Saved"
    before_dir.mkdir(parents=True, exist_ok=True)
    saved_dir.mkdir(parents=True, exist_ok=True)

    content_root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve()

    # 1) Backup & retune ShopLighting emissive materials (MI_StaffLampWick parent, etc.) to match softer GlowTint()
    surface_dir = content_root / FOLDER.removeprefix("/Game/")
    for f in sorted(surface_dir.glob("M_*.uasset")):
        if not (before_dir / "Content" / f.relative_to(content_root)).exists():
            snapshot(f, content_root, before_dir)
    retuned_materials = retune_saved_surfaces()
    for pkg in retuned_materials:
        asset_file = content_root / (pkg.split(".")[0].removeprefix("/Game/") + ".uasset")
        if asset_file.exists():
            snapshot(asset_file, content_root, saved_dir)

    # 2) Backup L_AbandonedVillage.umap before loading/modifying
    map_file = content_root / (LEVEL.removeprefix("/Game/") + ".umap")
    if not map_file.exists():
        raise RuntimeError(f"Missing village map file: {map_file}")
    before_map = before_dir / "Village.before.umap"
    if not before_map.exists():
        shutil.copy2(map_file, before_map)
    before_sha = sha256_file(map_file)
    stamp = map_file.stat().st_mtime_ns

    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world:
        raise RuntimeError(f"Cannot load map {LEVEL}")
    eas = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)

    gunshop_specs = {
        "VillageGunshop.Group.Lamp.ShowroomChandelier": (5.4, 1350.0, GUNSHOP_WARM, 2.4, 28.0, 48.0, 0.32, 3200.0, 600.0),
        "VillageGunshop.Group.Lamp.CounterChandelier":  (5.4, 1350.0, GUNSHOP_WARM, 2.4, 28.0, 48.0, 0.32, 3200.0, 600.0),
        "VillageGunshop.Group.Lamp.LoftChandelier":     (5.0, 1350.0, GUNSHOP_WARM, 2.4, 28.0, 48.0, 0.32, 3200.0, 600.0),
        "VillageGunshop.Group.Lamp.SampleWall":         (4.6, 1200.0, GUNSHOP_WARM, 2.4, 26.0, 44.0, 0.32, 3200.0, 600.0),
        "VillageGunshop.Group.Lamp.Bench":              (4.8, 1200.0, GUNSHOP_WARM, 2.4, 26.0, 44.0, 0.32, 3200.0, 600.0),
        "VillageGunshop.Group.Lamp.StairLanding":       (4.4, 1200.0, GUNSHOP_WARM, 2.4, 26.0, 44.0, 0.32, 3200.0, 600.0),
        "VillageGunshop.Group.Lamp.LoftSouth":          (4.6, 1200.0, GUNSHOP_WARM, 2.4, 26.0, 44.0, 0.32, 3200.0, 600.0),
        "VillageGunshop.Group.Lamp.LoftLanding":        (4.5, 1200.0, GUNSHOP_WARM, 2.4, 26.0, 44.0, 0.32, 3200.0, 600.0),
        "VillageGunshop.Group.Lamp.BounceFront":        (2.6, 1450.0, BOUNCE_COOL,  2.2, 115.0, 140.0, 0.15, 3200.0, 600.0),
        "VillageGunshop.Group.Lamp.BounceRear":         (2.5, 1450.0, BOUNCE_COOL,  2.2, 115.0, 140.0, 0.15, 3200.0, 600.0),
        "VillageGunshop.Group.Lamp.LoftBounce":         (2.6, 1450.0, BOUNCE_COOL,  2.2, 115.0, 140.0, 0.15, 3200.0, 600.0),
        "VillageGunshop.Group.Lamp.PotbellyHearth":     (2.8,  460.0, HEARTH_WARM,  2.4, 18.0, 30.0, 0.25, 2400.0, 500.0),
    }

    records = []
    sites_touched = set()

    for actor in eas.get_all_level_actors():
        label = actor.get_actor_label()
        lights = list(actor.get_components_by_class(u.PointLightComponent))
        if not lights:
            continue

        for light in lights:
            if isinstance(light, u.SpotLightComponent):
                continue
            ctags = set(str(t) for t in light.component_tags)
            cname = light.get_name()
            before = dict(
                intensity=round(float(light.get_editor_property("intensity")), 3),
                units=str(light.get_editor_property("intensity_units")),
                radius=round(float(light.get_editor_property("attenuation_radius")), 1),
                use_inv_sq=bool(light.get_editor_property("use_inverse_squared_falloff")),
                source_radius=round(float(light.get_editor_property("source_radius")), 2),
                soft_source_radius=round(float(light.get_editor_property("soft_source_radius")), 2),
                cast_shadows=bool(light.get_editor_property("cast_shadows")),
            )

            action = None
            actor.modify()

            if label == "Village_Carpenter_Repaired":
                apply_soft_light(light, intensity=11.5, radius_cm=1450.0, color=WARM_NEUTRAL, max_draw_dist=3400.0, fade_range=650.0)
                action = "carpenter_soft"
            elif label == "Village_02_Tavern":
                apply_soft_light(light, intensity=10.5, radius_cm=1450.0, color=WARM_NEUTRAL, max_draw_dist=3400.0, fade_range=650.0)
                action = "tavern_soft"
            elif label == "Village_Herbalist_Repaired":
                apply_soft_light(light, intensity=11.0, radius_cm=1450.0, color=WARM_NEUTRAL, max_draw_dist=3200.0, fade_range=600.0)
                action = "herbalist_soft"
            elif label == "Village_05_Windmill":
                apply_soft_light(light, intensity=11.5, radius_cm=1400.0, color=WARM_NEUTRAL, max_draw_dist=3200.0, fade_range=600.0)
                action = "windmill_soft"
            elif label == "Village_06_Bakery":
                if "VillageBakery.Group.Light0" in ctags:
                    apply_soft_light(light, intensity=6.5, radius_cm=720.0, color=OVEN_WARM,
                                     source_radius=22.0, soft_source_radius=38.0, specular_scale=0.30,
                                     max_draw_dist=2800.0, fade_range=550.0)
                    action = "bakery_oven_soft"
                else:
                    apply_soft_light(light, intensity=11.5, radius_cm=1450.0, color=WARM_NEUTRAL, max_draw_dist=3200.0, fade_range=600.0)
                    action = "bakery_soft"
            elif label == "Village_09_Gunshop":
                if "VillageGunshop.Restored" in ctags:
                    matched = next((k for k in gunshop_specs if k in ctags), None)
                    if not matched:
                        raise RuntimeError(f"Unmapped active Gunshop light {cname} tags={sorted(ctags)}")
                    i, r, col, exp, sr, ssr, spec, dd, fd = gunshop_specs[matched]
                    apply_soft_light(light, intensity=i, radius_cm=r, color=col, falloff_exp=exp,
                                     source_radius=sr, soft_source_radius=ssr, specular_scale=spec,
                                     max_draw_dist=dd, fade_range=fd)
                    action = f"gunshop_soft:{matched.rsplit('.', 1)[-1]}"
                else:
                    light.modify()
                    light.set_intensity(0.0)
                    light.set_visibility(False)
                    light.set_hidden_in_game(True)
                    action = "gunshop_retired_muted"
            elif label == "Village_07_MagicShop":
                if "VillageMagicShop.Restored" in ctags:
                    apply_soft_light(light, intensity=10.5, radius_cm=1450.0, color=MAGIC_WARM,
                                     source_radius=32.0, soft_source_radius=52.0, specular_scale=0.35,
                                     max_draw_dist=3400.0, fade_range=650.0)
                    action = "magicshop_soft"
                else:
                    light.modify()
                    light.set_intensity(0.0)
                    light.set_visibility(False)
                    light.set_hidden_in_game(True)
                    action = "magicshop_retired_muted"
            elif label == "Village_Stable_MasterHouse_Lights":
                apply_soft_light(light, intensity=10.0, radius_cm=1350.0, color=WARM_NEUTRAL, max_draw_dist=3200.0, fade_range=600.0)
                action = "stable_masterhouse_soft"
            elif label == "Village_Stable_Dressing_YardLights":
                old_r = before["radius"]
                if old_r >= 750.0:
                    apply_soft_light(light, intensity=8.8, radius_cm=1600.0, color=STABLE_YARD_WARM,
                                     falloff_exp=2.5, source_radius=32.0, soft_source_radius=56.0,
                                     specular_scale=0.25, max_draw_dist=4200.0, fade_range=850.0)
                    action = "stable_yard_post_soft"
                elif old_r >= 580.0:
                    apply_soft_light(light, intensity=5.8, radius_cm=1100.0, color=WARM_NEUTRAL,
                                     falloff_exp=2.5, source_radius=26.0, soft_source_radius=44.0,
                                     specular_scale=0.28, max_draw_dist=3400.0, fade_range=650.0)
                    action = "stable_stall_front_soft"
                else:
                    apply_soft_light(light, intensity=5.0, radius_cm=950.0, color=WARM_NEUTRAL,
                                     falloff_exp=2.5, source_radius=26.0, soft_source_radius=44.0,
                                     specular_scale=0.28, max_draw_dist=3200.0, fade_range=600.0)
                    action = "stable_stall_interior_soft"
            else:
                # Any other unforeseen village interior point light gets standard soft profile
                apply_soft_light(light, intensity=11.0, radius_cm=1400.0, color=WARM_NEUTRAL, max_draw_dist=3200.0, fade_range=600.0)
                action = "other_village_soft"

            sites_touched.add(label)
            after = dict(
                intensity=round(float(light.get_editor_property("intensity")), 3),
                units=str(light.get_editor_property("intensity_units")),
                radius=round(float(light.get_editor_property("attenuation_radius")), 1),
                use_inv_sq=bool(light.get_editor_property("use_inverse_squared_falloff")),
                falloff_exp=round(float(light.get_editor_property("light_falloff_exponent")), 2),
                source_radius=round(float(light.get_editor_property("source_radius")), 2),
                soft_source_radius=round(float(light.get_editor_property("soft_source_radius")), 2),
                cast_shadows=bool(light.get_editor_property("cast_shadows")),
                max_draw_dist=round(float(light.get_editor_property("max_draw_distance")), 1),
            )
            records.append(dict(actor=label, component=cname, action=action, before=before, after=after))

    expected_sites = {
        "Village_Carpenter_Repaired",
        "Village_02_Tavern",
        "Village_Herbalist_Repaired",
        "Village_05_Windmill",
        "Village_06_Bakery",
        "Village_09_Gunshop",
        "Village_07_MagicShop",
        "Village_Stable_MasterHouse_Lights",
        "Village_Stable_Dressing_YardLights",
    }
    missing = expected_sites - sites_touched
    if missing:
        raise RuntimeError(f"Missing expected village lighting sites: {sorted(missing)}")

    if map_file.stat().st_mtime_ns != stamp:
        raise RuntimeError("L_AbandonedVillage.umap changed externally during authoring")
    if not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
        raise RuntimeError(f"Failed saving {LEVEL}")

    saved_map = snapshot(map_file, content_root, saved_dir)
    after_sha = sha256_file(map_file)

    tint = u.VillageInteriorLighting.glow_tint()
    receipt = dict(
        level=LEVEL,
        before_backup=str(before_map),
        before_sha256=before_sha,
        saved_copy=str(saved_map),
        after_sha256=after_sha,
        retuned_materials=retuned_materials,
        interior_glow_tint_linear=[round(tint.r, 4), round(tint.g, 4), round(tint.b, 4)],
        interior_emission_strength=round(float(u.VillageInteriorLighting.get_emission_strength()), 3),
        total_lights_processed=len(records),
        active_lights_upgraded=sum(1 for r in records if not r["action"].endswith("_muted")),
        retired_lights_muted=sum(1 for r in records if r["action"].endswith("_muted")),
        sites=sorted(sites_touched),
        records=records,
    )
    receipt_path = out_dir / "lighting-rebalance-receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"VILLAGE_LIGHTS_REBALANCED total={len(records)} active={receipt['active_lights_upgraded']} muted={receipt['retired_lights_muted']} receipt={receipt_path}", flush=True)


if __name__ == "__main__":
    main()
