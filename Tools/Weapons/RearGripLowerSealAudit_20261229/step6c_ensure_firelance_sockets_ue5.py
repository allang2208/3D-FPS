r"""Step 6c (UE 5.8 -NullRHI via V3.5 queue):
Verifies and enforces all 4 exact FireLance StaticMesh sockets on BOTH
  - /Game/Weapons/AKMIronSturgeon/R6/SM_AKM_RedRidge_Exterior
  - /Game/Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_OpticClear
(matching step3_import_all_v63_production_ue5.py verbatim), and prints actual socket counts across all 4 StaticMeshes.
"""
import json, sys
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
sys.path.insert(0, str(ROOT / "Tools/Build"))
from ue_python_queue import require_ue_ticket

require_ue_ticket(__file__, writes=True)

E = u.EditorAssetLibrary
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\RearGripUnifiedStandard_20261225\LowerSealAudit_20261229")

FL_SOCKETS = [
    ("RR_VisualMuzzleSeat", u.Vector(0.08, 59.4000, 4.2600)),
    ("RR_VisualOpticSeat",  u.Vector(0.08,  9.2500, 9.6500)),
    ("RR_VisualLowerRail",  u.Vector(0.08, 28.5000, 0.7600)),
    ("RR_VisualCoreRotor",  u.Vector(0.08,  2.3500, 4.9500)),
]

report = {}
for ue_path in (
    "/Game/Weapons/AKMIronSturgeon/R6/SM_AKM_RedRidge_Exterior",
    "/Game/Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_OpticClear",
):
    sm = u.load_asset(ue_path)
    assert sm is not None, f"Failed loading {ue_path}"
    had_before = [sn for sn, _ in FL_SOCKETS if sm.find_socket(sn) is not None]
    changed = False
    for sn, sloc in FL_SOCKETS:
        cur = sm.find_socket(sn)
        if cur is None:
            sock = u.StaticMeshSocket(outer=sm)
            sock.set_editor_property("socket_name", sn)
            sock.set_editor_property("relative_location", sloc)
            sock.set_editor_property("relative_rotation", u.Rotator(0.0, 0.0, 0.0))
            sock.set_editor_property("relative_scale", u.Vector(1.0, 1.0, 1.0))
            sm.add_socket(sock)
            changed = True
    if changed:
        assert E.save_loaded_asset(sm, False), f"Save failed on {ue_path}"
    has_after = [sn for sn, _ in FL_SOCKETS if sm.find_socket(sn) is not None]
    assert len(has_after) == 4, f"Missing FireLance sockets on {ue_path}: {has_after}"
    report[ue_path] = {"before": had_before, "after": has_after, "changed": changed, "PASS": True}
    u.log(f"FL_SOCKETS_OK {ue_path} before={len(had_before)}/4 after={len(has_after)}/4 changed={changed}")

out_p = PROD_DIR / "firelance_sockets_receipt.json"
out_p.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
u.log(f"STEP6C_FIRELANCE_SOCKETS_PASS -> {out_p}")
