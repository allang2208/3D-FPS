"""Bind real UE5 Chaos Cloth (UWitchRebuiltClothingAsset + C++-authored Plan A heavy wool-velvet
UChaosClothConfig + BackstopRadius/BackstopDistance + Tasset-locked MaxDistance + v20/v21 collision
capsules & ball_l/r toe spheres) to all 4 ArcaneTemplarSet20261202 Cuirass+Robe SkeletalMeshes.

MUST be executed on FPSGAME.uproject (NOT TS01Shoulders.uproject!) because
unreal.FPSModularOutfitComponent.build_mage_robe_drape_for_body lives in FPSGAME C++ module!
Run under mutex Local\\CodexUeMcp-Port-8000 with -nullrhi:
  UnrealEditor-Cmd.exe FPSGAME.uproject -run=pythonscript -script=... -nullrhi -unattended -nop4 -nosplash
"""
import json
from pathlib import Path
import unreal as u

P = Path("D:/FPS3D/FPSGAME")
SET = P / "SourceAssets/ArcaneTemplarSet20261202"
BASE = "/Game/Characters/ModularOutfit20260924/ArcaneTemplarSet20261202/Cuirass/Wear"
JASON_RECIPE = str(SET / "at_robe_collision_jason.json")
KAITLIN_RECIPE = str(SET / "at_robe_collision_kaitlin.json")

E = u.EditorAssetLibrary

TARGETS = [
    ("Jason",   "world", f"{BASE}/Jason/SK_AT_Cuirass_Jason_world",     JASON_RECIPE),
    ("Jason",   "owner", f"{BASE}/Jason/SK_AT_Cuirass_Jason_owner",     JASON_RECIPE),
    ("Kaitlin", "world", f"{BASE}/Kaitlin/SK_AT_Cuirass_Kaitlin_world", KAITLIN_RECIPE),
    ("Kaitlin", "owner", f"{BASE}/Kaitlin/SK_AT_Cuirass_Kaitlin_owner", KAITLIN_RECIPE),
]


def readback_config_props(cloth_asset):
    """Read back actual reflected ChaosClothConfig & ChaosClothSharedSimConfig properties from UAsset."""
    out = {}
    try:
        cfg_map = cloth_asset.get_editor_property("cloth_configs")
        for _, cfg in cfg_map.items():
            if not cfg:
                continue
            cname = cfg.get_class().get_name()
            if cname == "ChaosClothConfig":
                for prop in (
                    "Density",
                    "CollisionThickness",
                    "FrictionCoefficient",
                    "DampingCoefficient",
                    "LocalDampingCoefficient",
                    "bUseCCD",
                    "bUseLegacyBackstop",
                    "AngularVelocityScale",
                    "bEnableLinearVelocityClamping",
                    "bEnableAngularVelocityClamping",
                    "MaxAngularVelocity",
                ):
                    try:
                        val = cfg.get_editor_property(prop)
                        out[prop] = val if isinstance(val, (bool, int, float, str)) else str(val)
                    except Exception:
                        pass
                for wprop in ("AnimDriveStiffness", "AnimDriveDamping", "BendingStiffnessWeighted", "EdgeStiffnessWeighted"):
                    try:
                        wv = cfg.get_editor_property(wprop)
                        out[wprop] = [round(float(wv.get_editor_property("Low")), 4), round(float(wv.get_editor_property("High")), 4)]
                    except Exception:
                        pass
            elif cname == "ChaosClothSharedSimConfig":
                for prop in ("IterationCount", "MaxIterationCount", "SubdivisionCount"):
                    try:
                        out[f"Shared_{prop}"] = int(cfg.get_editor_property(prop))
                    except Exception:
                        pass
    except Exception as exc:
        out["readback_error"] = str(exc)
    return out


def main():
    receipt = {}
    for body, mode, asset_path, recipe in TARGETS:
        mesh = u.load_asset(asset_path)
        if not mesh:
            raise RuntimeError(f"Missing Cuirass SkeletalMesh: {asset_path}")
        ok = u.FPSModularOutfitComponent.build_mage_robe_drape_for_body(mesh, recipe)
        if not ok:
            raise RuntimeError(f"build_mage_robe_drape_for_body returned False for {asset_path} (recipe={recipe!r})")
        cloth_assets = list(mesh.get_editor_property("mesh_clothing_assets"))
        if not cloth_assets:
            raise RuntimeError(f"No mesh_clothing_assets found on {asset_path} after cloth build!")

        readback = readback_config_props(cloth_assets[0])
        if int(readback.get("Shared_SubdivisionCount", 0)) < 2 or int(readback.get("Shared_IterationCount", 0)) < 6:
            raise RuntimeError(
                f"Expected V8Final Plan A Shared_SubdivisionCount>=2 & IterationCount>=6 on {asset_path}, got {readback}! "
                "Ensure FPSGAMEEditor C++ module was rebuilt with updated FPSMageRobeAuthoring.cpp."
            )

        E.set_metadata_tag(mesh, "ATClothBound", "v26_planA_v8final_lean578")
        if not E.save_loaded_asset(mesh, False):
            raise RuntimeError(f"Failed saving cloth-bound {asset_path}")

        info = {
            "asset": mesh.get_path_name(),
            "recipe": recipe,
            "cloth_assets": [c.get_name() for c in cloth_assets],
            "cloth_classes": [c.get_class().get_name() for c in cloth_assets],
            "readback_cloth_config": readback,
        }
        receipt[f"{body}_{mode}"] = info
        u.log(f"AT_CLOTH_BOUND {asset_path}: cloth={info['cloth_assets']} readback={readback}")

    (SET / "saved-cloth.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log("AT_BIND_ROBE_CLOTH_ALL_DONE")


if __name__ == "__main__":
    main()
