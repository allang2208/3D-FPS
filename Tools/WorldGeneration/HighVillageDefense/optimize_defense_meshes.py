"""Add traditional distance LODs to a limited set of village defense meshes in UE 5.8."""
import hashlib
import json
import os
import runpy
import shutil
from pathlib import Path

import unreal as u


def idle_editor():
    if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
        editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
        if editor.get_game_world() or u.EditorLevelLibrary.get_pie_worlds(False):
            raise RuntimeError("DEFENSE_PAUSED PIE active")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def build():
    idle_editor()
    lib = runpy.run_path(str(Path(__file__).with_name("defense_mesh_inventory.py")), run_name="inventory")
    root, out = lib["ROOT"], lib["OUT"]
    ed, inspect = lib["ED"], lib["inspect_mesh"]
    baseline = out / "before.json"
    data = {m["path"]: m for m in json.loads(baseline.read_text(encoding="utf-8"))}
    receipt = out / "changed.json"
    saved = json.loads(receipt.read_text(encoding="utf-8")) if receipt.exists() else {}
    # Keep fine shafts, string, transparent guides, arch profiles and effects out of automatic reduction.
    medium = [(0.58, 0.18), (0.30, 0.065)]
    large = [(0.53, 0.26), (0.24, 0.12), (0.11, 0.045)]
    ghost = [(0.45, 0.55), (0.18, 0.30), (0.075, 0.14)]
    # These short curved parts protrude at low fractions. Keep their outlines fuller.
    curved = [(0.72, 0.15), (0.47, 0.055)]
    targets = {
        "spire": {"LightningSpireBase": medium, "LightningSpireMast": large, "LightningSpirePreview": ghost},
        "siege": {"BallistaBase": medium, "BallistaLimbL": medium, "BallistaLimbR": medium,
                  "BallistaWindlass": medium, "TrebuchetStone": curved,
                  "BallistaPreview": ghost, "TrebuchetPreview": ghost},
        "turret": {"SmartTurretBase": curved, "SmartTurretCradle": curved, "SmartTurretSlide": medium,
                   "SmartTurretYaw": medium, "SmartTurretPreview": [(0.55, 0.48), (0.28, 0.19)]},
        "kettle": {"OilHandPot": medium, "OilHearth": curved}
    }
    plan = {p: targets[g][p.rsplit("/SM_", 1)[-1]] for p, g in lib["catalog"].items()
            if g in targets and p.rsplit("/SM_", 1)[-1] in targets[g]}
    if len(plan) != sum(map(len, targets.values())):
        raise RuntimeError("Unexpected defense catalog")
    dirty = {p.get_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
    if set(plan) & dirty:
        raise RuntimeError("DEFENSE_PAUSED dirty " + str(set(plan) & dirty))
    keys = ("size", "zmin", "materials", "collision", "trace", "nanite")
    refused = {}
    for path, levels in plan.items():
        idle_editor()
        rel = Path(path.removeprefix("/Game/") + ".uasset")
        asset = root / "Content" / rel
        if path in saved and saved[path].get("after_sha") == digest(asset):
            continue
        before = data[path]
        if asset.stat().st_mtime > baseline.stat().st_mtime or before["nanite"] or len(before["lod"]) != 1:
            raise RuntimeError("Source changed " + path)
        sm = u.EditorAssetLibrary.load_asset(path)
        now = inspect(sm, before["group"], path)
        if any(now[k] != before[k] for k in (*keys, "lod")):
            raise RuntimeError("Loaded mesh differs from source " + path)
        backups = {}
        for suffix in (".uasset", ".ubulk", ".uexp", ".uptnl"):
            src = asset.with_suffix(suffix)
            if not src.exists():
                continue
            dst = out / "original" / rel.with_suffix(suffix)
            dst.parent.mkdir(exist_ok=True, parents=True)
            if not dst.exists():
                shutil.copy2(src, dst)
            backups[suffix] = digest(src)
            if backups[suffix] != digest(dst):
                raise RuntimeError("Backup differs " + str(dst))
        record = dict(original=backups, before=before["lod"], levels=levels, collision_boxes=now["boxes"])
        saved[path] = record
        write_json(receipt, saved)
        options = u.StaticMeshReductionOptions()
        settings = []
        for fraction, threshold in [(1., 1.), *levels]:
            level = u.StaticMeshReductionSettings()
            level.percent_triangles = fraction
            level.screen_size = threshold
            settings.append(level)
        options.auto_compute_lod_screen_size = False
        options.reduction_settings = settings
        if ed.set_lods(sm, options) < 1:
            raise RuntimeError("Failed to build " + path)
        result = inspect(sm, before["group"], path)
        lod = result["lod"]
        # UE culls against the union of all LODs. Permit a small expansion of that
        # envelope only. Authored collision (including each box pose) stays exact.
        extent_delta = [round(b-a, 3) for a, b in zip(before["size"], result["size"])]
        if (len(lod) != len(settings) or lod[0] != before["lod"][0] or min(lod) <= 0
                or any(result[k] != before[k] for k in ("materials", "nanite", "collision", "trace"))
                or any(d < -0.01 or d > max(0.5, s*0.015) for d, s in zip(extent_delta, before["size"]))
                or abs(result["zmin"] - before["zmin"]) > 1.0
                or record["collision_boxes"] != result["boxes"] or digest(asset) != backups[".uasset"]):
            refused[path] = {k: [before[k], result[k]] for k in keys if result[k] != before[k]}
            write_json(out / "refused.json", refused)
            u.log_warning("DEFENSE_SKIPPED " + path + " " + str(lod))
            continue
        if not u.EditorAssetLibrary.save_loaded_asset(sm, False):
            raise RuntimeError("Failed to save " + path)
        record.update(after=lod, screens=result["screens"], envelope_change_cm=extent_delta, after_sha=digest(asset))
        write_json(receipt, saved)
        u.log("DEFENSE_LOD " + path + " " + str(lod))
    u.log("DEFENSE_SAVED " + str(sum("after_sha" in v for v in saved.values())))
    if refused:
        raise RuntimeError("DEFENSE_SKIPPED " + str(len(refused)))


if __name__ == "__main__":
    build()
