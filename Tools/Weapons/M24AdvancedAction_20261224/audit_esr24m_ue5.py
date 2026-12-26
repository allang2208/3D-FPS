r"""Independent Cold-Start UE 5.8 -NullRHI Persistence Readback Audit for ESR-24M Upgrade."""
import json
from pathlib import Path
import unreal as u

SM = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
L  = u.MaterialEditingLibrary

MESHES = [
    "/Game/Weapons/M24/AdvancedAction20261029/Meshes/SM_M24_m24_advanced_action",
    "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_AdvancedFront_ForIndependentGrip",
    "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_ReceiverStock_Advanced",
    "/Game/Weapons/M24/CarbonSpine20261104/Meshes/SM_M24_CarbonSpine_Advanced",
]
TEXS = [
    "/Game/Weapons/M24/AdvancedAction20261224/Textures/T_ESR24M_Receiver_BaseColor_4K",
    "/Game/Weapons/M24/AdvancedAction20261224/Textures/T_ESR24M_Receiver_ORM_4K",
    "/Game/Weapons/M24/AdvancedAction20261224/Textures/T_ESR24M_Receiver_NormalDX_4K",
    "/Game/Weapons/M24/AdvancedAction20261224/Textures/T_ESR24M_Forend_BaseColor_4K",
    "/Game/Weapons/M24/AdvancedAction20261224/Textures/T_ESR24M_Forend_ORM_4K",
    "/Game/Weapons/M24/AdvancedAction20261224/Textures/T_ESR24M_Forend_NormalDX_4K",
]
MATS = [
    "/Game/Weapons/M24/AdvancedAction20261224/Materials/M_ESR24M_Receiver",
    "/Game/Weapons/M24/AdvancedAction20261224/Materials/M_ESR24M_Forend",
]

report = {"meshes": {}, "textures": {}, "materials": {}, "all_passed": True}

for p in TEXS:
    t = u.load_asset(p)
    assert t, f"Missing tex {p}"
    # Force resident mips in offscreen audit so blueprint_get_size_x/y reports true 4096x4096 rather than async 32x32 placeholder
    try:
        t.set_force_mip_levels_to_be_resident(True, True, 0)
    except Exception:
        pass
    rec = {
        "comp": str(t.get_editor_property("compression_settings")),
        "srgb": bool(t.get_editor_property("srgb")),
        "size": [int(t.blueprint_get_size_x()), int(t.blueprint_get_size_y())],
        "max_size": int(t.get_editor_property("max_texture_size")),
        "never_stream": bool(t.get_editor_property("never_stream")),
    }
    report["textures"][t.get_name()] = rec
    if rec["size"] != [4096, 4096]:
        report["all_passed"] = False

for p in MATS:
    m = u.load_asset(p)
    assert m, f"Missing mat {p}"
    st = L.get_statistics(m)
    params = [str(x) for x in L.get_scalar_parameter_names(m)]
    rec = {
        "ps": int(st.num_pixel_shader_instructions),
        "vs": int(st.num_vertex_shader_instructions),
        "static_lit": bool(m.get_editor_property("used_with_static_lighting")),
        "has_weapon_wetness": "WeaponWetness" in params,
    }
    report["materials"][m.get_name()] = rec
    if rec["ps"] <= 0 or not rec["static_lit"] or not rec["has_weapon_wetness"]:
        report["all_passed"] = False

for p in MESHES:
    m = u.load_asset(p)
    assert m, f"Missing mesh {p}"
    bb = m.get_bounding_box()
    n_lod = SM.get_lod_count(m)
    ss = [round(float(x), 3) for x in SM.get_lod_screen_sizes(m)]
    lods = [{"lod": i, "tris": int(m.get_num_triangles(i)), "verts": int(SM.get_number_verts(m, i))} for i in range(n_lod)]
    b0 = SM.get_lod_build_settings(m, 0)
    nanite_on = bool(m.get_editor_property("nanite_settings").get_editor_property("enabled"))
    col_cnt = int(SM.get_simple_collision_count(m))
    slots = [{"slot": str(s.material_slot_name), "mat": s.material_interface.get_path_name() if s.material_interface else None}
             for s in m.get_editor_property("static_materials")]
    rec = {
        "min_cm": [round(bb.min.x, 3), round(bb.min.y, 3), round(bb.min.z, 3)],
        "max_cm": [round(bb.max.x, 3), round(bb.max.y, 3), round(bb.max.z, 3)],
        "lod_count": n_lod,
        "screen_sizes": ss,
        "lods": lods,
        "nanite": nanite_on,
        "simple_collisions": col_cnt,
        "mikk": bool(b0.get_editor_property("use_mikk_t_space")),
        "hp_tan": bool(b0.get_editor_property("use_high_precision_tangent_basis")),
        "fp_uv": bool(b0.get_editor_property("use_full_precision_u_vs")),
        "recomp_nrm": bool(b0.get_editor_property("recompute_normals")),
        "slots": slots,
    }
    report["meshes"][m.get_name()] = rec
    if n_lod != 4 or any(x["tris"] <= 0 for x in lods) or any(x <= 0 for x in ss) or not rec["mikk"] or nanite_on or col_cnt != 0:
        report["all_passed"] = False

out_p = Path(r"D:\FPS3D\FPSGAME\Work\M24AdvancedAction_20261224\Model_R1\ue_coldstart_audit.json")
f_out = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M24AdvancedAction_20261224\Model_R1\ue_coldstart_audit.json")
out_p.write_text(json.dumps(report, indent=2), encoding="utf-8")
f_out.write_text(json.dumps(report, indent=2), encoding="utf-8")
u.log("COLDSTART_AUDIT_RESULT " + json.dumps({"all_passed": report["all_passed"]}))
if not report["all_passed"]:
    raise RuntimeError("Cold-start audit FAILED! Inspect ue_coldstart_audit.json")
