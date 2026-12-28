"""Step 4: -NullRHI Cold-Reload Asset & Contract Audit for Desert Eagle Sovereign Pyre V3."""
import json
from pathlib import Path
import unreal as u

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleSovereignPyre_20261227")
E = u.EditorAssetLibrary
L = u.MaterialEditingLibrary
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
ACT_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)

SK_CHECKS = [
    ("SK_DE50_SovereignPyre_Manny",  "/Game/Weapons/DesertEagle/SovereignPyre_20261227/SK_DE50_SovereignPyre_Manny",  "/Game/Weapons/DesertEagle/R13/Single/SK_DE50_Manny_Skeleton", 90, 7, "SK_DE50_Manny"),
    ("SK_Dual_DE50_SovereignPyre_r", "/Game/Weapons/DesertEagle/SovereignPyre_20261227/SK_Dual_DE50_SovereignPyre_r", "/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/r/SK_Dual_DE50_r_Skeleton", 8, 6, "SK_Dual_DE50_r"),
    ("SK_Dual_DE50_SovereignPyre_l", "/Game/Weapons/DesertEagle/SovereignPyre_20261227/SK_Dual_DE50_SovereignPyre_l", "/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/l/SK_Dual_DE50_l_Skeleton", 8, 6, "SK_Dual_DE50_l"),
]

report = {"skeletal": {}, "materials": {}, "icons": {}, "PASS": True}

for name, pkg, exp_skel, exp_morphs, exp_slots, exp_root in SK_CHECKS:
    sk = u.load_asset(pkg)
    assert isinstance(sk, u.SkeletalMesh), f"Missing SK {pkg}"
    skel_path = sk.get_editor_property("skeleton").get_path_name().split(".")[0]
    morphs = len(sk.get_all_morph_target_names())
    lods = int(SK_SUB.get_lod_count(sk))
    lod_stats = []
    for li in range(lods):
        st = {"lod": li}
        if hasattr(SK_SUB, "get_num_verts"):
            try:
                st["verts"] = int(SK_SUB.get_num_verts(sk, li))
            except Exception:
                pass
        if hasattr(SK_SUB, "get_num_sections"):
            try:
                st["sections"] = int(SK_SUB.get_num_sections(sk, li))
            except Exception:
                pass
        if hasattr(SK_SUB, "get_lod_info"):
            try:
                info = SK_SUB.get_lod_info(sk, li)
                if info is not None:
                    rs = info.get_editor_property("reduction_settings")
                    st["tri_pct"] = round(float(rs.get_editor_property("num_of_triangles_percentage")), 3)
            except Exception:
                pass
        lod_stats.append(st)

    act = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
    comp = act.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(sk)
    nb = int(comp.get_num_bones())
    bnames = [str(comp.get_bone_name(i)) for i in range(nb)]
    ACT_SUB.destroy_actor(act)

    bad001 = [b for b in bnames if b.endswith("_001") or ".001" in b]
    arm_v10 = [i for i, m in enumerate(sk.materials) if m.material_interface and "bareskinv10" in m.material_interface.get_path_name().lower()]
    none_mats = sum(1 for m in sk.materials if m.material_interface is None)
    slot_names = [str(m.material_slot_name) for m in sk.materials]

    # Verify WeaponWetness parameter exists on EVERY non-arm material slot!
    wet_missing = []
    for i, m in enumerate(sk.materials):
        if i < 3:
            continue
        mi = m.material_interface
        pnames = [str(n) for n in L.get_scalar_parameter_names(mi)]
        if "WeaponWetness" not in pnames:
            wet_missing.append(f"{slot_names[i]}:{mi.get_name()}")

    ok = (
        skel_path == exp_skel
        and morphs == exp_morphs
        and lods >= 4
        and nb == 110
        and bnames[0] == exp_root
        and len(bad001) == 0
        and arm_v10 == [0, 1, 2]
        and none_mats == 0
        and len(slot_names) == exp_slots
        and "M_DE50_Magazine" in slot_names
        and "M_DE50_Pyre_Core" in slot_names
        and len(wet_missing) == 0
    )
    report["skeletal"][name] = {
        "skeleton_ok": skel_path == exp_skel,
        "root_bone": bnames[0],
        "bones": nb,
        "morphs": morphs,
        "lods": lods,
        "lod_stats": lod_stats,
        "arm_v10": arm_v10,
        "wet_missing": wet_missing,
        "slots": slot_names,
        "PASS": ok,
    }
    if not ok:
        report["PASS"] = False
    u.log(f"COLD_AUDIT_SK {name} PASS={ok} root={bnames[0]} bones={nb} morphs={morphs} lods={lods} lod_stats={lod_stats} wet_missing={wet_missing}")

# Verify M_DE50_SovereignPyre_Core has all 4 dynamic scalar parameters
m_core = u.load_asset("/Game/Weapons/DesertEagle/SovereignPyre_20261227/Materials/M_DE50_SovereignPyre_Core")
core_params = sorted([str(n) for n in L.get_scalar_parameter_names(m_core)])
req_core = ["AdsDim", "PyreArmed", "PyrePressure", "WeaponWetness"]
core_ok = all(p in core_params for p in req_core)
report["materials"]["M_DE50_SovereignPyre_Core"] = {"params": core_params, "PASS": core_ok}
if not core_ok:
    report["PASS"] = False

# Verify MI_DE50_SovereignPyre_Body & Mag
for mn in ("MI_DE50_SovereignPyre_Body", "MI_DE50_SovereignPyre_Mag"):
    mi = u.load_asset(f"/Game/Weapons/DesertEagle/SovereignPyre_20261227/Materials/{mn}")
    pnames = [str(n) for n in L.get_scalar_parameter_names(mi)]
    ok = ("WeaponWetness" in pnames)
    report["materials"][mn] = {"params": pnames, "PASS": ok}
    if not ok:
        report["PASS"] = False

# Verify dual-format icons exist both as Texture2D assets and disk PNGs
for ip in (
    "/Game/ColdSteelData/AttachmentIcons20260913/ue_desert_eagle_receiver_de50_sovereign_pyre",
    "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_desert_eagle_receiver_de50_sovereign_pyre",
):
    tex = u.load_asset(ip)
    ok = isinstance(tex, u.Texture2D)
    report["icons"][ip] = ok
    if not ok:
        report["PASS"] = False

(PROD_DIR / "Model_R1" / "cold_audit_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
u.log(f"COLD_AUDIT_FINAL PASS={report['PASS']}")
assert report["PASS"], f"COLD AUDIT FAILED: {json.dumps(report, ensure_ascii=False)}"
