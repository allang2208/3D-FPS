"""Step 11B: Upgrade the 4 attached rotating core/ring StaticMeshes under
/Game/Weapons/M16A2/AstralOrrery_20261215/Rings/ from 1 LOD -> 3 Non-Nanite LODs
(100% / 45% / 18%, explicit ScreenSize=[1.0, 0.25, 0.08], zero collision preserved)
for 3P teammate distance optimization (-82% distant tris, zero 1P quality loss).
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

TARGETS = [
    "/Game/Weapons/M16A2/AstralOrrery_20261215/Rings/SM_M16Astral_OrbCore",
    "/Game/Weapons/M16A2/AstralOrrery_20261215/Rings/SM_M16Astral_Ring1_InnerGold",
    "/Game/Weapons/M16A2/AstralOrrery_20261215/Rings/SM_M16Astral_Ring2_MidPlatinum",
    "/Game/Weapons/M16A2/AstralOrrery_20261215/Rings/SM_M16Astral_Ring3_OuterHalo",
]
OUT = Path(r"F:\FPSGAMEData\ArtProduction\M16AstralOrrery_20261215\closeout_ring_lods_receipt.json")

E = u.EditorAssetLibrary
SMSub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

results = []
for pkg in TARGETS:
    sm = u.load_asset(pkg)
    assert isinstance(sm, u.StaticMesh), f"Missing StaticMesh: {pkg}"
    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", False)
    sm.set_editor_property("nanite_settings", ns)

    lod_opts = u.StaticMeshReductionOptions()
    lod_opts.auto_compute_lod_screen_size = False
    r0 = u.StaticMeshReductionSettings(); r0.percent_triangles = 1.00; r0.screen_size = 1.00
    r1 = u.StaticMeshReductionSettings(); r1.percent_triangles = 0.45; r1.screen_size = 0.25
    r2 = u.StaticMeshReductionSettings(); r2.percent_triangles = 0.18; r2.screen_size = 0.08
    lod_opts.reduction_settings = [r0, r1, r2]
    SMSub.set_lods(sm, lod_opts)
    SMSub.remove_collisions(sm)

    saved = E.save_loaded_asset(sm, False)
    assert saved, f"Failed saving {pkg}"
    lod_count = int(SMSub.get_lod_count(sm))
    lod_tris = [int(sm.get_num_triangles(i)) for i in range(lod_count)]
    assert lod_count == 3 and not bool(sm.get_editor_property("nanite_settings").get_editor_property("enabled"))
    results.append({
        "path": sm.get_path_name(),
        "nanite": False,
        "lods": lod_count,
        "lod_tris": lod_tris,
        "saved": bool(saved),
    })

OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("CLOSEOUT_RING_LODS_UPGRADED: " + json.dumps(results, ensure_ascii=False))
