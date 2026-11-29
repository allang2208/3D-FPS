"""UE 5.8 authoring script for Dragon Breath Volume V8 R7 Material & Color Upgrade.

Upgrades M_DragonVolumeFlame_R2 / MI_DragonVolumeFlame_R2 in-place (automatically picked up by
active Range2x20261019/NS_DragonVolume AND VolumeV8/NS_DragonVolume without modifying Niagara fluid
simulation, GPU grid resolution, C++ gameplay, or pre-warm PSO readiness).

Backs up pre-R7 M_DragonVolumeFlame_R2.uasset & MI_DragonVolumeFlame_R2.uasset before writing.
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
DEST = "/Game/Skills/DragonBreath20261013/VolumeV8"
SRC_DIR = ROOT / "SourceAssets/DragonBreath20261013/VolumeV8R7_20261128"
PROD_DIR = Path("F:/FPSGAMEData/ArtProduction/DragonBreathR7_20261128")
REVISION = "DragonBreathVolumeV8R7_20261128"

EAL = u.EditorAssetLibrary
LIB = u.MaterialEditingLibrary


def sha256(path: Path) -> str:
    if not path.is_file():
        return ""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def disk_uasset(asset_path: str) -> Path:
    return ROOT / "Content" / (asset_path.split(".")[0].removeprefix("/Game/") + ".uasset")


def find_or_create_node(mat, cls, tag: str):
    for node in LIB.get_material_expressions(mat):
        if isinstance(node, cls) and str(node.get_editor_property("desc")) == tag:
            return node
    node = LIB.create_material_expression(mat, cls)
    node.set_editor_property("desc", tag)
    return node


def configure_custom(mat, tag: str, code: str, input_specs: dict, out_type):
    node = find_or_create_node(mat, u.MaterialExpressionCustom, tag)
    pins = []
    for name in input_specs.keys():
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    node.set_editor_property("inputs", pins)
    node.set_editor_property("output_type", out_type)
    node.set_editor_property("code", code)
    for name, (src_expr, src_pin) in input_specs.items():
        if not LIB.connect_material_expressions(src_expr, src_pin, node, name):
            raise RuntimeError(f"{tag}: failed to wire {name}")
    return node


def run():
    cmdline = str(u.SystemLibrary.get_command_line()).lower()
    if "-run=" not in cmdline and "-nullrhi" not in cmdline:
        les = u.get_editor_subsystem(u.LevelEditorSubsystem)
        if les and hasattr(les, "is_in_play_in_editor") and les.is_in_play_in_editor():
            raise RuntimeError("PIE_ACTIVE_ABORT")

    # Backup pre-R7 uassets once (for instant rollback)
    backup_dir = PROD_DIR / "BeforeR6"
    backup_dir.mkdir(parents=True, exist_ok=True)
    for name in ("M_DragonVolumeFlame_R2", "MI_DragonVolumeFlame_R2"):
        src_file = disk_uasset(f"{DEST}/{name}")
        dst_file = backup_dir / f"{name}.uasset"
        if src_file.is_file() and not dst_file.is_file():
            shutil.copy2(src_file, dst_file)

    base = u.load_asset(f"{DEST}/M_DragonVolumeFlame_R2")
    mi = u.load_asset(f"{DEST}/MI_DragonVolumeFlame_R2")
    if not base or not mi:
        raise RuntimeError("Missing M_DragonVolumeFlame_R2 or MI_DragonVolumeFlame_R2")

    # Locate verified existing volume graph anchor nodes (from M_DragonVolumeFlame_R2.t3d)
    nodes_by_name = {e.get_name(): e for e in LIB.get_material_expressions(base)}
    vol_tex = nodes_by_name.get("MaterialExpressionTextureSampleParameterVolume_0")
    local_uvw = nodes_by_name.get("MaterialExpressionStaticSwitchParameter_1")
    grid_extents = nodes_by_name.get("MaterialExpressionVectorParameter_5")
    density_switch = nodes_by_name.get("MaterialExpressionStaticSwitchParameter_0")
    color_switch = nodes_by_name.get("MaterialExpressionStaticSwitchParameter_2")
    opacity_switch = nodes_by_name.get("MaterialExpressionStaticSwitchParameter_3")
    density_offset = nodes_by_name.get("MaterialExpressionScalarParameter_3")
    temp_offset = nodes_by_name.get("MaterialExpressionScalarParameter_6")
    temp_range = nodes_by_name.get("MaterialExpressionScalarParameter_7")
    color_min = nodes_by_name.get("MaterialExpressionScalarParameter_9")
    color_max = nodes_by_name.get("MaterialExpressionScalarParameter_10")

    missing = [k for k, v in {
        "VolumeTex": vol_tex, "LocalUVW": local_uvw, "GridExtents": grid_extents,
        "DensitySwitch": density_switch, "ColorSwitch": color_switch, "OpacitySwitch": opacity_switch,
        "DensityOffset": density_offset, "TempOffset": temp_offset, "TempRange": temp_range,
        "ColorMin": color_min, "ColorMax": color_max,
    }.items() if v is None]
    if missing:
        raise RuntimeError("Missing expected nodes in M_DragonVolumeFlame_R2: " + ", ".join(missing))

    time_node = find_or_create_node(base, u.MaterialExpressionTime, "DragonVolume.Time.R7")

    # 0. Install R7.2 Pre-Sample Anisotropic 3D Curl-Gyroid Domain Warp (zero extra volume samples!)
    warp_code = (SRC_DIR / "DragonFlameWarpR7.hlsl").read_text(encoding="utf-8")
    warp_node = configure_custom(
        base,
        "DragonVolume.DomainWarp.R7",
        warp_code,
        {
            "LocalUVW": (local_uvw, ""),
            "GridExtents": (grid_extents, "RGB"),
            "T": (time_node, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    if not LIB.connect_material_expressions(warp_node, "", vol_tex, "UVs"):
        raise RuntimeError("Failed to bind R7.2 DomainWarp -> VolumeTex.UVs")

    # 1. Upgrade DragonVolume.ColorRamp.R2 in place with R7.2 ACES fiery blackbody + anisotropic ribbons
    color_code = (SRC_DIR / "DragonFlameColorR7.hlsl").read_text(encoding="utf-8")
    color_ramp = configure_custom(
        base,
        "DragonVolume.ColorRamp.R2",
        color_code,
        {
            "Temperature": (vol_tex, "G"),
            "Density": (vol_tex, "R"),
            "LocalUVW": (local_uvw, ""),
            "GridExtents": (grid_extents, "RGB"),
            "T": (time_node, ""),
            "ColorMin": (color_min, ""),
            "ColorMax": (color_max, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    for pin in ("True", "False"):
        if not LIB.connect_material_expressions(color_ramp, "", color_switch, pin):
            raise RuntimeError("Failed to bind R7 ColorRamp -> ColorSwitch." + pin)

    # 2. Install R7.2 Ragged Flame-Tongue Extinction on Temperature Opacity switch
    ext_code = (SRC_DIR / "DragonFlameExtinctionR7.hlsl").read_text(encoding="utf-8")
    ext_node = configure_custom(
        base,
        "DragonVolume.Extinction.R7",
        ext_code,
        {
            "Temperature": (vol_tex, "G"),
            "LocalUVW": (local_uvw, ""),
            "GridExtents": (grid_extents, "RGB"),
            "T": (time_node, ""),
            "TempOffset": (temp_offset, ""),
            "TempRange": (temp_range, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    for pin in ("True", "False"):
        if not LIB.connect_material_expressions(ext_node, "", opacity_switch, pin):
            raise RuntimeError("Failed to bind R7 Extinction -> OpacitySwitch." + pin)

    # 3. Install R7.2 Feathery Charcoal Ash Erosion on Density switch
    dens_code = (SRC_DIR / "DragonFlameDensityR7.hlsl").read_text(encoding="utf-8")
    dens_node = configure_custom(
        base,
        "DragonVolume.DensityErosion.R7",
        dens_code,
        {
            "Density": (vol_tex, "R"),
            "Temperature": (vol_tex, "G"),
            "LocalUVW": (local_uvw, ""),
            "GridExtents": (grid_extents, "RGB"),
            "T": (time_node, ""),
            "DensityOffset": (density_offset, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    for pin in ("True", "False"):
        if not LIB.connect_material_expressions(dens_node, "", density_switch, pin):
            raise RuntimeError("Failed to bind R7 DensityErosion -> DensitySwitch." + pin)

    EAL.set_metadata_tag(base, "DragonVolume.ColorCurve", REVISION + "_R73")
    EAL.set_metadata_tag(base, "DragonVolume.ExtinctionCurve", REVISION + "_R73")
    EAL.set_metadata_tag(base, "DragonVolume.DomainWarp", REVISION + "_R73")

    # Verify MI parameters + warm dark-charcoal smoke tint (matches Meteor R9.2 / Hot Oil soot)
    LIB.set_material_instance_parent(mi, base)
    LIB.set_material_instance_scalar_parameter_value(mi, "DragonColorMin", 0.35)
    LIB.set_material_instance_scalar_parameter_value(mi, "DragonColorMax", 160.0)
    LIB.set_material_instance_vector_parameter_value(mi, "Smoke Color", u.LinearColor(0.36, 0.31, 0.28, 1.0))
    LIB.update_material_instance(mi)

    errors = [str(e) for e in LIB.recompile_material(base)]
    if errors:
        raise RuntimeError("M_DragonVolumeFlame_R2 compile failed:\n" + "\n".join(errors))
    if hasattr(u, "DragonBreathAuthorLibrary"):
        if not u.DragonBreathAuthorLibrary.compile_material_assets([base, mi]):
            raise RuntimeError("DragonBreathAuthorLibrary.compile_material_assets failed")

    for asset in (base, mi):
        if not EAL.save_loaded_asset(asset, False):
            raise RuntimeError("Save failed: " + asset.get_path_name())
        u.log("DRAGON_R7_SAVED " + asset.get_path_name())

    entries = []
    for a in (base, mi):
        p = a.get_path_name().split(".")[0]
        f = disk_uasset(p)
        entries.append(dict(asset=p, file=str(f), size=f.stat().st_size if f.is_file() else 0, sha256=sha256(f)))

    PROD_DIR.mkdir(parents=True, exist_ok=True)
    receipt = dict(
        revision=REVISION,
        assets=entries,
        niagara_modified=False,
        gameplay_modified=False,
        extra_volume_texture_samples=0,
        backup_dir=str(backup_dir),
    )
    receipt_path = PROD_DIR / "vfx-import-receipt.json"
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    u.log("DRAGON_R7_COMPLETE " + str(receipt_path))


if __name__ == "__main__":
    run()
