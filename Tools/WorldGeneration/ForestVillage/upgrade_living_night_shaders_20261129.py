"""Upgrade M_VillageWarmWindow & M_VillageDistantBeacon for staggered dusk/dawn ignition + probe UDS Sky properties.

VillageLivingNightOptPass20261129:
1. Backs up M_VillageWarmWindow.uasset & M_VillageDistantBeacon.uasset with SHA-256 receipts.
2. Patches M_VillageWarmWindow Custom HLSL so individual rooms/windows ignite progressively across dusk
   (PerInstanceRandom stagger 0.0..0.44, ramp width 0.36) while staying 100% full brightness at NightIntensity=1.0.
3. Patches M_VillageDistantBeacon Custom HLSL so Mode 0 (lamp halos) & Mode 2 (ground spills) ignite sequentially
   across dusk while Mode 1 (valley haze dome) stays smooth.
4. Probes exact UDS Ultra_Dynamic_Sky CDO property names & defaults for Exposure Bias Night / Moon / Volumetric Fog.
"""
import datetime
import hashlib
import json
import shutil
from pathlib import Path

import unreal as u

PROJECT_ROOT = Path("D:/FPS3D/FPSGAME")
CONTENT_ROOT = PROJECT_ROOT / "Content"
BATCH_DIR = Path("F:/FPSGAMEData/ArtProduction/VillageLivingNight/Pass20261129")
BEFORE_CONTENT = BATCH_DIR / "Before" / "Content"

WINDOW_PKG = "/Game/WorldGeneration/TemperateHills/ShopLighting/M_VillageWarmWindow"
BEACON_PKG = "/Game/WorldGeneration/TemperateHills/ShopLighting/M_VillageDistantBeacon"
UDS_CLASS  = "/Game/UltraDynamicSky/Blueprints/Ultra_Dynamic_Sky.Ultra_Dynamic_Sky_C"

lib = u.EditorAssetLibrary
mat_ed = u.MaterialEditingLibrary


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pkg_to_disk(pkg_path: str) -> Path:
    clean = pkg_path.split(".")[0]
    return CONTENT_ROOT / (clean[6:] + ".uasset")


def backup_pkg(pkg_path: str) -> tuple[str | None, str]:
    disk = pkg_to_disk(pkg_path)
    dst = BEFORE_CONTENT / disk.relative_to(CONTENT_ROOT)
    if disk.exists() and not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(disk, dst)
    return (sha256_file(dst) if dst.exists() else None), str(dst)


def patch_warm_window() -> dict:
    before_sha, backup_path = backup_pkg(WINDOW_PKG)
    mat = u.load_asset(WINDOW_PKG)
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Missing {WINDOW_PKG}")

    custom_nodes = [e for e in mat_ed.get_material_expressions(mat) if isinstance(e, u.MaterialExpressionCustom)]
    if not custom_nodes:
        raise RuntimeError(f"No Custom node in {WINDOW_PKG}")
    node = custom_nodes[0]
    code = str(node.get_editor_property("code"))

    old_line = "float env = NightIntensity * nearFade * farFade;"
    new_block = (
        "float staggerStart = Rand * 0.44;\n"
        "float staggerNight = smoothstep(staggerStart, min(1.0, staggerStart + 0.36), NightIntensity);\n"
        "float env = staggerNight * nearFade * farFade;"
    )
    if "staggerStart" not in code:
        if old_line not in code:
            raise RuntimeError(f"Unexpected M_VillageWarmWindow code layout:\n{code[:400]}")
        code = code.replace(old_line, new_block, 1)
        mat.modify()
        node.set_editor_property("code", code)
        errs = mat_ed.recompile_material(mat)
        if errs:
            raise RuntimeError(f"Compile errors on {WINDOW_PKG}: {errs}")
        if not lib.save_loaded_asset(mat, False):
            raise RuntimeError(f"Save failed on {WINDOW_PKG}")
        u.log(f"[LIVING-NIGHT] Patched {WINDOW_PKG} with staggered dusk ignition")
    else:
        u.log(f"[LIVING-NIGHT] {WINDOW_PKG} already has staggered dusk ignition")

    disk = pkg_to_disk(WINDOW_PKG)
    return {
        "package": WINDOW_PKG,
        "before_sha256": before_sha,
        "after_sha256": sha256_file(disk) if disk.exists() else None,
        "backup_path": backup_path,
    }


def patch_distant_beacon() -> dict:
    before_sha, backup_path = backup_pkg(BEACON_PKG)
    mat = u.load_asset(BEACON_PKG)
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Missing {BEACON_PKG}")

    exprs = list(mat_ed.get_material_expressions(mat))
    custom_nodes = [e for e in exprs if isinstance(e, u.MaterialExpressionCustom)]
    u.log(f"[LIVING-NIGHT] {BEACON_PKG} custom_nodes={len(custom_nodes)}")
    patched = False
    for idx, node in enumerate(custom_nodes):
        desc = str(node.get_editor_property("description"))
        code = str(node.get_editor_property("code"))
        in_names = [str(ci.get_editor_property("input_name")) for ci in node.get_editor_property("inputs")]
        u.log(f"[LIVING-NIGHT] Beacon Custom[{idx}] desc='{desc}' inputs={in_names}")
        if "NightIntensity" in in_names and "Mode" in in_names:
            if "staggerNight" not in code:
                # Ensure Rand input exists
                if "Rand" not in in_names:
                    rand_node = mat_ed.create_material_expression(mat, u.MaterialExpressionPerInstanceRandom, -1250, 780)
                    inputs = list(node.get_editor_property("inputs"))
                    ci = u.CustomInput()
                    ci.set_editor_property("input_name", "Rand")
                    inputs.append(ci)
                    node.set_editor_property("inputs", inputs)
                    if not mat_ed.connect_material_expressions(rand_node, "", node, "Rand"):
                        raise RuntimeError("Failed wiring Rand into M_VillageDistantBeacon")
                # Replace NightIntensity reference cleanly: stagger Mode 0 (lamp halos) & Mode 2 (ground spill), keep Mode 1 (valley dome) smooth!
                prefix = (
                    "float beaconStaggerStart = Rand * 0.46;\n"
                    "float beaconStagger = smoothstep(beaconStaggerStart, min(1.0, beaconStaggerStart + 0.30), NightIntensity);\n"
                    "float effNight = (abs(Mode - 1.0) < 0.3) ? NightIntensity : beaconStagger;\n"
                )
                if "NightIntensity *" in code:
                    new_code = prefix + code.replace("NightIntensity *", "effNight *")
                elif "* NightIntensity" in code:
                    new_code = prefix + code.replace("* NightIntensity", "* effNight")
                else:
                    raise RuntimeError(f"Could not locate NightIntensity multiplier in Beacon code:\n{code[:600]}")
                mat.modify()
                node.set_editor_property("code", new_code)
                errs = mat_ed.recompile_material(mat)
                if errs:
                    raise RuntimeError(f"Compile errors on {BEACON_PKG}: {errs}")
                if not lib.save_loaded_asset(mat, False):
                    raise RuntimeError(f"Save failed on {BEACON_PKG}")
                u.log(f"[LIVING-NIGHT] Patched {BEACON_PKG} Custom[{idx}] with staggered dusk lamp halos")
                patched = True
            else:
                u.log(f"[LIVING-NIGHT] {BEACON_PKG} Custom[{idx}] already patched")
                patched = True

    disk = pkg_to_disk(BEACON_PKG)
    return {
        "package": BEACON_PKG,
        "patched": patched,
        "before_sha256": before_sha,
        "after_sha256": sha256_file(disk) if disk.exists() else None,
        "backup_path": backup_path,
    }


def probe_uds_sky_properties() -> dict:
    cls = u.load_class(None, UDS_CLASS)
    if not cls:
        u.log_warning(f"[UDS-PROBE] Could not load {UDS_CLASS}")
        return {"loaded": False}
    cdo = u.get_default_object(cls)
    props = {}
    keywords = ("exposure", "night", "moon", "volumetric_fog", "fog_density")
    # Inspect python-exposed properties on CDO
    for attr in dir(cdo):
        low = attr.lower()
        if any(k in low for k in keywords):
            try:
                val = cdo.get_editor_property(attr)
                if isinstance(val, (int, float, bool, str)):
                    props[attr] = val
            except Exception:
                pass
    # Also inspect exact Blueprint variable names via Kismet/Blueprint reflection if accessible
    bp_path = "/Game/UltraDynamicSky/Blueprints/Ultra_Dynamic_Sky"
    bp = u.load_asset(bp_path)
    u.log(f"[UDS-PROBE] Loaded CDO={cdo.get_name()} matched_props={len(props)}")
    for k, v in sorted(props.items()):
        u.log(f"[UDS-PROBE] prop {k} = {v}")
    return {"loaded": True, "matched_props": props}


def main():
    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    BEFORE_CONTENT.mkdir(parents=True, exist_ok=True)
    win_res = patch_warm_window()
    bea_res = patch_distant_beacon()
    uds_res = probe_uds_sky_properties()

    receipt = {
        "batch": "VillageLivingNightOptPass20261129",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "warm_window": win_res,
        "distant_beacon": bea_res,
        "uds_probe": uds_res,
    }
    out = BATCH_DIR / "shader-and-uds-receipt.json"
    out.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"[LIVING-NIGHT] COMPLETE receipt={out}")


if __name__ == "__main__":
    main()
