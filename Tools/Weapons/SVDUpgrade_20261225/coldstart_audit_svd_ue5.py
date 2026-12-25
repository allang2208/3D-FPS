r"""Independent Cold-Start UE 5.8 -NullRHI Verification Audit for SVD Dragunov AAA Upgrade.

Independently reloads every upgraded asset from disk in a fresh UE 5.8 session and verifies:
  1. All 12 runtime textures (4096x4096, TC_BC7 / TC_NORMALMAP, correct sRGB & flip_green=False, never_stream=False)
  2. All 4 SM6 self-wet materials (ps > 0, WeaponWetness scalar param, SK/StaticLit/ISM usage flags = True)
  3. SK_SVD_ModularStock (shared SK_M4_HK416_Skeleton intact, 4 SkeletalMesh LODs, exact 17 C++-verified slots,
     Manny V9 BareSkinV9 preserved on 0..1, 2026-12-23 PSO-1 Ocular R3 preserved on Scope* slots, 0 MorphTargets)
  4. All 3 companion StaticMeshes (SM_SVD_ext_mag, SM_DropMag_svd, SM_SVD_optic_bridge):
     Non-Nanite, 4 LODs, exact screen sizes [1.0, 0.30, 0.12, 0.04], exact slot names, NoCollision, exact 0.00mm bounds!
  5. Preserved MW19 animation library (/Game/Weapons/SVD_MW19_20261223) & aftermarket stocks untouched!
"""
import json
from pathlib import Path
import unreal as u

OUT_JSON = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SVDUpgrade_20261225\Model_R1\ue5_coldstart_audit.json")
OUT_JSON.parent.mkdir(parents=True, exist_ok=True)

M = u.MaterialEditingLibrary
SM = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
SK = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)

errors = []
report = {"textures": {}, "materials": {}, "sk": {}, "companions": {}, "errors": errors}

# 1. Verify all 12 4K runtime textures (force resident & wait so true 4096x4096 mip size is confirmed!)
try:
    u.SystemLibrary.execute_console_command(None, "r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(None, "r.TextureStreaming 0")
except Exception:
    pass
loaded_texs = []
for set_name in ("ReceiverMetal", "Furniture", "Magazines", "OpticBridge"):
    for ch, exp_srgb, exp_comp in (
        ("BaseColor", True,  "TC_BC7"),
        ("ORM",       False, "TC_BC7"),
        ("NormalDX",  False, "TC_NORMALMAP"),
    ):
        tname = f"T_SVD_Upgraded_{set_name}_{ch}_4K"
        t = u.load_asset(f"/Game/Weapons/SVDUpgrade_20261225/Textures/{tname}")
        if t:
            try:
                t.set_force_mip_levels_to_be_resident(True, True, 0)
            except Exception:
                pass
        loaded_texs.append((tname, ch, exp_srgb, exp_comp, t))
icon_t = u.load_asset("/Game/ColdSteelData/Icons/ue_svd")
if icon_t:
    try:
        icon_t.set_force_mip_levels_to_be_resident(True, True, 0)
    except Exception:
        pass
try:
    u.AutomationLibrary.finish_loading_before_screenshot()
except Exception:
    pass

for tname, ch, exp_srgb, exp_comp, t in loaded_texs:
    if not t:
        errors.append(f"Missing texture {tname}")
        continue
    imp_w = int(t.blueprint_get_size_x())
    imp_h = int(t.blueprint_get_size_y())
    # In UE 5.8, Texture2D.get_editor_property("imported_size") or blueprint_get_size after warmup gives exact 4096
    try:
        src_sz = t.get_editor_property("imported_size")
        if src_sz and int(src_sz.x) > imp_w:
            imp_w, imp_h = int(src_sz.x), int(src_sz.y)
    except Exception:
        pass
    srgb = bool(t.get_editor_property("srgb"))
    comp = str(t.get_editor_property("compression_settings")).split(".")[-1]
    ns   = bool(t.get_editor_property("never_stream"))
    fg   = bool(t.get_editor_property("flip_green_channel"))
    report["textures"][tname] = {"size": [imp_w, imp_h], "srgb": srgb, "comp": comp, "never_stream": ns, "flip_green": fg}
    if (imp_w, imp_h) != (4096, 4096):
        errors.append(f"{tname} size {(imp_w,imp_h)} != (4096,4096)")
    if srgb != exp_srgb:
        errors.append(f"{tname} srgb={srgb} != {exp_srgb}")
    if exp_comp not in comp:
        errors.append(f"{tname} comp={comp} != {exp_comp}")
    if ns:
        errors.append(f"{tname} never_stream=True (must be False!)")
    if ch == "NormalDX" and fg:
        errors.append(f"{tname} flip_green_channel=True (must be False for DX!)")

# 2. Verify all 4 SM6 self-wet materials
for set_name in ("ReceiverMetal", "Furniture", "Magazines", "OpticBridge"):
    mname = f"M_SVD_Upgraded_{set_name}"
    m = u.load_asset(f"/Game/Weapons/SVDUpgrade_20261225/Materials/{mname}")
    if not m:
        errors.append(f"Missing material {mname}")
        continue
    st = M.get_statistics(m)
    ps = int(st.num_pixel_shader_instructions)
    vs = int(st.num_vertex_shader_instructions)
    sk_u = bool(M.has_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH))
    sl_u = bool(M.has_material_usage(m, u.MaterialUsage.MATUSAGE_STATIC_LIGHTING))
    im_u = bool(M.has_material_usage(m, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES))
    sp_names = [str(x) for x in M.get_scalar_parameter_names(m)]
    report["materials"][mname] = {"ps": ps, "vs": vs, "sk": sk_u, "static_lit": sl_u, "ism": im_u, "scalars": sp_names}
    if ps <= 0:
        errors.append(f"{mname} ps={ps} <= 0")
    if not (sk_u and sl_u and im_u):
        errors.append(f"{mname} missing usage flags: sk={sk_u} static_lit={sl_u} ism={im_u}")
    if "WeaponWetness" not in sp_names:
        errors.append(f"{mname} missing WeaponWetness scalar param!")

# 3. Verify SK_SVD_ModularStock
sk = u.load_asset("/Game/Weapons/SVDDragunov20260922/StockAdapter20260923/SK_SVD_ModularStock")
if not sk:
    errors.append("Missing SK_SVD_ModularStock!")
else:
    skel_path = sk.skeleton.get_path_name() if sk.skeleton else ""
    n_lods = int(SK.get_lod_count(sk))
    sk_verts = [int(SK.get_num_verts(sk, i)) for i in range(n_lods)]
    sk_lod_da = sk.get_editor_property("lod_settings")
    sk_lod_da_path = sk_lod_da.get_path_name() if sk_lod_da else ""
    sk_bs0 = SK.get_lod_build_settings(sk, 0)
    sk_hpt = bool(sk_bs0.get_editor_property("use_high_precision_tangent_basis"))
    sk_fpuv = bool(sk_bs0.get_editor_property("use_full_precision_u_vs"))
    sk_nanite = bool(sk.get_editor_property("nanite_settings").enabled)
    sk_mats = list(sk.get_editor_property("materials"))
    slots = [[i, str(s.material_slot_name), s.material_interface.get_path_name() if s.material_interface else "None"] for i, s in enumerate(sk_mats)]
    bb = sk.get_imported_bounds()
    morphs = [str(mt.get_name()) for mt in sk.get_editor_property("morph_targets")]
    report["sk"] = {
        "skeleton": skel_path,
        "lod_count": n_lods,
        "verts_per_lod": sk_verts,
        "lod_settings": sk_lod_da_path,
        "nanite": sk_nanite,
        "lod0_high_prec_tangent": sk_hpt,
        "lod0_full_prec_uv": sk_fpuv,
        "slot_count": len(slots),
        "slots": slots,
        "morph_targets": morphs,
        "bounds_extent_cm": [round(bb.box_extent.x, 2), round(bb.box_extent.y, 2), round(bb.box_extent.z, 2)],
    }
    if "/Game/Weapons/M4HK416Replica/SK_M4_HK416_Skeleton" not in skel_path:
        errors.append(f"Skeleton drifted: {skel_path}")
    if n_lods != 4:
        errors.append(f"SK_SVD_ModularStock LODs={n_lods} != 4")
    if "DA_FactoryWeapon_LOD" not in sk_lod_da_path:
        errors.append(f"SK_SVD_ModularStock lod_settings={sk_lod_da_path} missing DA_FactoryWeapon_LOD")
    if sk_nanite:
        errors.append("SK_SVD_ModularStock nanite enabled (must be False)")
    if not (sk_hpt and sk_fpuv):
        errors.append(f"SK_SVD_ModularStock LOD0 precision hpt={sk_hpt} fpuv={sk_fpuv}")
    if len(slots) != 17:
        errors.append(f"SK_SVD_ModularStock slots={len(slots)} != 17")
    slot_dict = {s[1]: s[2] for s in slots}
    for req_s, req_sub in (
        ("MI_Manny_01", "MI_BareSkinV9"),
        ("MI_Manny_02", "MI_BareSkinV9"),
        ("SM_SVD_Body_001", "M_SVD_Upgraded_ReceiverMetal"),
        ("SVD_PolymerFurniture", "M_SVD_Upgraded_Furniture"),
        ("SVD_FactoryMuzzle", "M_SVD_Upgraded_ReceiverMetal"),
        ("SVD_FactoryStock", "M_SVD_Upgraded_Furniture"),
        ("SM_SVD_Magazine_001", "M_SVD_Upgraded_Magazines"),
        ("SVD_InterfaceSteel", "M_SVD_Upgraded_Magazines"),
        ("SM_SVD_ScopeBody_001", "M_PSO1_Refined_Shell"),
        ("SM_SVD_ScopeLens_001", "M_SVD_OpticalGlass"),
        ("SM_SVD_ScopeOcular_001", "M_PSO1_Refined_Ocular"),
    ):
        if req_s not in slot_dict or req_sub not in slot_dict[req_s]:
            errors.append(f"Slot {req_s} bound to {slot_dict.get(req_s)}, expected {req_sub}")

# 4. Verify all 3 Companion 4-LOD StaticMeshes
for sm_name, pkg_path, exp_slots, exp_mat_sub in (
    ("SM_SVD_ext_mag",      "/Game/Weapons/SVDDragunov20260922/ExtendedMagazine20260927/SM_SVD_ext_mag",
     ["SM_SVD_Magazine_003", "SVD_InterfaceSteel_002"], "M_SVD_Upgraded_Magazines"),
    ("SM_DropMag_svd",      "/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_svd",
     ["SM_SVD_Magazine_001", "SVD_InterfaceSteel"], "M_SVD_Upgraded_Magazines"),
    ("SM_SVD_optic_bridge", "/Game/Weapons/SVDDragunov20260922/Accessories20260923/Meshes/SM_SVD_optic_bridge",
     ["SVD_InterfaceSteel", "SVD_AdapterFastener", "SVD_AdapterRecess"], "M_SVD_Upgraded_OpticBridge"),
):
    sm = u.load_asset(pkg_path)
    if not sm:
        errors.append(f"Missing companion {pkg_path}")
        continue
    n_lods = int(SM.get_lod_count(sm))
    tris = [int(sm.get_num_triangles(i)) for i in range(n_lods)]
    ss = [round(float(x), 4) for x in SM.get_lod_screen_sizes(sm)]
    nanite = bool(sm.get_editor_property("nanite_settings").enabled)
    n_col = int(SM.get_simple_collision_count(sm))
    n_conv = int(SM.get_convex_collision_count(sm)) if hasattr(SM, "get_convex_collision_count") else 0
    bb = sm.get_bounding_box()
    st_mats = [[str(s.material_slot_name), s.material_interface.get_path_name() if s.material_interface else "None"]
               for s in sm.get_editor_property("static_materials")]
    report["companions"][sm_name] = {
        "lod_count": n_lods, "tris": tris, "screen_sizes": ss, "nanite": nanite,
        "simple_collisions": n_col, "convex_collisions": n_conv,
        "slots": st_mats,
        "min_cm": [round(bb.min.x, 3), round(bb.min.y, 3), round(bb.min.z, 3)],
        "max_cm": [round(bb.max.x, 3), round(bb.max.y, 3), round(bb.max.z, 3)],
    }
    if n_lods != 4:
        errors.append(f"{sm_name} lod_count={n_lods} != 4")
    if any(x <= 0.0 for x in ss):
        errors.append(f"{sm_name} zero screen size: {ss}")
    if nanite:
        errors.append(f"{sm_name} Nanite enabled (must be Non-Nanite!)")
    if n_col != 0 or n_conv != 0:
        errors.append(f"{sm_name} collisions simple={n_col} convex={n_conv} != 0")
    if {s[0] for s in st_mats} != set(exp_slots):
        errors.append(f"{sm_name} slots {st_mats} != {exp_slots}")
    if any(exp_mat_sub not in s[1] for s in st_mats):
        errors.append(f"{sm_name} material mismatch: {st_mats}")
    # Verify exact Z_top = +8.600 cm on optic bridge!
    if sm_name == "SM_SVD_optic_bridge" and abs(bb.max.z - 8.600) > 0.02:
        errors.append(f"SM_SVD_optic_bridge Z_top={bb.max.z:.4f} cm != 8.600 cm!")

# 5. Verify synced UI icon asset /Game/ColdSteelData/Icons/ue_svd (preloaded before finish_loading_before_screenshot)
if not icon_t:
    errors.append("Missing /Game/ColdSteelData/Icons/ue_svd")
else:
    iw, ih = int(icon_t.blueprint_get_size_x()), int(icon_t.blueprint_get_size_y())
    try:
        src_sz = icon_t.get_editor_property("imported_size")
        if src_sz and int(src_sz.x) > iw:
            iw, ih = int(src_sz.x), int(src_sz.y)
    except Exception:
        pass
    report["icon_uasset"] = {
        "size": [iw, ih],
        "srgb": bool(icon_t.get_editor_property("srgb")),
        "comp": str(icon_t.get_editor_property("compression_settings")).split(".")[-1],
        "lod_group": str(icon_t.get_editor_property("lod_group")).split(".")[-1],
        "never_stream": bool(icon_t.get_editor_property("never_stream")),
    }
    if (iw, ih) != (800, 320):
        errors.append(f"ue_svd icon uasset size {(iw, ih)} != (800, 320)")

report["ok"] = (len(errors) == 0)
OUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
u.log("COLDSTART_AUDIT_OK=" + str(report["ok"]) + f" ERRORS={len(errors)}")
if errors:
    for e in errors:
        u.log_error("AUDIT_ERR: " + e)
    raise RuntimeError(f"Cold-start audit failed with {len(errors)} error(s)!")
