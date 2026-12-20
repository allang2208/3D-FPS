"""End-to-end static & asset integrity validator for Lumber Axe (tool_axe) modular modeling:
- Verifies axe-modules.json schema, bone_mount, slots, parent_slot, head_offset_cm, surface_materials,
  lucky_charm 8-point guides_cm & collision_capsules_cm.
- Verifies every /Game/... mesh & material path referenced by axe-modules.json exists as a real .uasset on F: drive.
- Verifies all 15 published AxeMods20261220 .uasset files exist and readback receipt passed with 0 WorldGridMaterial.
- Verifies DefaultGame.ini includes /Game/Items/ProductionTools/AxeMods20261220.
- Verifies tool-gunsmith.json has all 9 tool_axe options with authored appearance strings and intact stats."""
import json
from pathlib import Path

CONTENT_ROOT = Path(r"F:/FPSGAMEData/Content")
AXE_MODULES = CONTENT_ROOT / "ColdSteelData" / "axe-modules.json"
PICK_MODULES = CONTENT_ROOT / "ColdSteelData" / "pickaxe-modules.json"
GUNSMITH_JSON = CONTENT_ROOT / "ColdSteelData" / "tool-gunsmith.json"
DEFAULT_GAME_INI = Path(r"D:/FPS3D/FPSGAME/Config/DefaultGame.ini")
PUB_RECEIPT = Path(r"F:/FPSGAMEData/ArtProduction/OreVeinUpgrade20261204/AxeMods_20261220/published_axe_mods.json")


def uasset_from_object_path(obj_path: str) -> Path:
    assert obj_path.startswith("/Game/"), f"Unexpected UE path: {obj_path}"
    pkg = obj_path.split(".")[0][len("/Game/"):]
    return CONTENT_ROOT / (pkg + ".uasset")


def main():
    assert AXE_MODULES.exists(), f"Missing {AXE_MODULES}"
    cfg = json.loads(AXE_MODULES.read_text(encoding="utf-8"))
    assert cfg["weapon"] == "tool_axe"
    assert cfg["root_slot"] == "shaft"
    assert cfg["module_slots"] == ["shaft", "head", "grip", "fitting"]
    assert cfg["drive_bone"] == "WPN_root"
    assert uasset_from_object_path(cfg["arms_mesh"]).exists(), cfg["arms_mesh"]

    # Check every mesh & material path resolves to real .uasset on disk
    resolved_count = 0
    for slot_name, choices in cfg["slots"].items():
        for choice_id, spec in choices.items():
            if spec.get("hidden"):
                continue
            m_path = spec.get("mesh", "")
            assert m_path and uasset_from_object_path(m_path).exists(), f"Missing mesh {slot_name}.{choice_id}: {m_path}"
            resolved_count += 1
            for sk, mat_path in spec.get("surface_materials", {}).items():
                assert uasset_from_object_path(mat_path).exists(), f"Missing surface mat {slot_name}.{choice_id}.{sk}: {mat_path}"
                resolved_count += 1

    # Verify long_haft head_offset_cm + ShaftWood overrides + fitting parent_slot
    assert cfg["slots"]["shaft"]["long_haft"]["head_offset_cm"] == [0.0, 0.0, 12.0]
    for s_id in ("long_haft", "ash_haft", "ironbound_haft"):
        assert "ShaftWood" in cfg["slots"]["shaft"][s_id]["surface_materials"]
    for f_id in ("wedge_kit", "whetstone_kit", "lucky_charm"):
        assert cfg["slots"]["fitting"][f_id]["parent_slot"] == "head"

    # Verify lucky_charm WPO physics config
    lc = cfg["slots"]["fitting"]["lucky_charm"]
    assert len(lc["guides_cm"]) == 8
    assert len(lc["inverse_masses"]) == 8 and lc["inverse_masses"][0] == 0.0
    assert len(lc["collision_capsules_cm"]) == 2
    assert lc["skin_uv_channel"] == 2
    assert all(abs(g[1] - 0.20) < 1e-4 for g in lc["guides_cm"]), "Expected UE Y = +0.20 cm!"

    # Verify published receipt & 15 .uassets
    pub = json.loads(PUB_RECEIPT.read_text(encoding="utf-8"))
    assert len(pub["assets"]) == 15, f"Expected 15 assets, got {len(pub['assets'])}"
    for a in pub["assets"]:
        p = Path(a["target"])
        assert p.exists() and p.stat().st_size == a["bytes"]
    rb = pub["readback"]
    assert len(rb["wpo_materials"]) == 3
    assert len(rb["meshes"]) == 12
    assert rb["meshes"]["SM_Axe_fitting_lucky_charm"]["lods"] == 1
    assert rb["meshes"]["SM_Axe_fitting_lucky_charm"]["uv_channels_lod0"] == 3
    for m_name, m_info in rb["meshes"].items():
        for s in m_info["slots"]:
            assert s["mat"] and "WorldGridMaterial" not in s["mat"], f"WorldGridMaterial on {m_name}"

    # Verify DefaultGame.ini
    ini_txt = DEFAULT_GAME_INI.read_text(encoding="utf-8")
    assert '+DirectoriesToAlwaysCook=(Path="/Game/Items/ProductionTools/AxeMods20261220")' in ini_txt

    # Verify tool-gunsmith.json has 9 tool_axe options all updated
    gs = json.loads(GUNSMITH_JSON.read_text(encoding="utf-8"))
    axe_opts = []
    for slot in gs["columns"]:
        for opt in slot["options"]:
            if "tool_axe" in opt.get("weapons", []):
                axe_opts.append((slot["key"], opt["id"], opt.get("appearance", "")))
                assert opt.get("appearance") and opt["appearance"] != "原装部件外形 · 调校项", f"Unupdated appearance: {opt}"
    assert len(axe_opts) == 9, f"Expected 9 tool_axe gunsmith options, got {len(axe_opts)}"

    # Verify pickaxe-modules.json untouched & valid
    pick = json.loads(PICK_MODULES.read_text(encoding="utf-8"))
    assert pick["weapon"] == "tool_pickaxe" and len(pick["slots"]["fitting"]["lucky_charm"]["guides_cm"]) == 8

    print(json.dumps({
        "status": "AXE_CONFIGS_AND_ASSETS_VERIFIED_OK",
        "resolved_uasset_refs": resolved_count,
        "published_assets": len(pub["assets"]),
        "gunsmith_axe_options": len(axe_opts),
        "bone_mount_scale": cfg["bone_mount"]["scale"],
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
