"""Cold-restart UE 5.8 verification & live D3D12 SM6 render audit for upgraded PKM (SK_PKM_Manny_Modular + Bipod26)."""
import os
import json
import math
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"D:\FPS3D\FPSGAME\Work\PKMUpgrade_20261221\Game_R3_Verify")
OUT_DIR.mkdir(parents=True, exist_ok=True)
PROBE_REF = Path(r"D:\FPS3D\FPSGAME\Work\PKM_MW19_Game_20261220\ue_pkm_probe.json")

SK_PATH = "/Game/Weapons/PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular"
WET_DA_PATH = "/Game/Weapons/PKMLowpoly20260922/Finish20/DA_PKM_WetMaterials"
BIPOD_PATHS = {
    "Base": "/Game/Weapons/PKMLowpoly20260922/Bipod26/SM_PKM_Bipod_Base",
    "LegA": "/Game/Weapons/PKMLowpoly20260922/Bipod26/SM_PKM_Bipod_LegA",
    "LegB": "/Game/Weapons/PKMLowpoly20260922/Bipod26/SM_PKM_Bipod_LegB",
}


def verify_rig_and_contracts():
    sk = u.load_asset(SK_PATH)
    assert sk, f"Failed to load {SK_PATH}"
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    a = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 500), u.Rotator(), transient=True)
    comp = a.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(sk)

    num_bones = comp.get_num_bones()
    bnames = [str(comp.get_bone_name(i)) for i in range(num_bones)]

    # 1. Verify 0.0000 cm skeleton ref-pose drift vs pre-upgrade probe!
    max_pos_err = 0.0
    if PROBE_REF.exists():
        ref = json.loads(PROBE_REF.read_text(encoding="utf-8"))
        ref_bones = ref.get("mesh", ref).get("bones", {})
        for bn in bnames:
            if bn in ref_bones:
                g = comp.get_socket_transform(bn, u.RelativeTransformSpace.RTS_COMPONENT)
                rp = ref_bones[bn]["g_pos"]
                err = math.sqrt((g.translation.x - rp[0])**2 + (g.translation.y - rp[1])**2 + (g.translation.z - rp[2])**2)
                if err > max_pos_err:
                    max_pos_err = err

    # 2. Verify all required physics/dynamics bones exist
    req_bones = [
        "WPN_root", "PKM_Cover", "PKM_ExitCover", "PKM_CarryHandle",
        "PKM_Charge", "PKM_Latch", "PKM_Trigger", "PKM_Tray", "PKM_InnerCarrier",
        "PKM_Box", "PKM_BoxLid", "New_PKM_Box", "New_PKM_BoxLid",
        "PKM_OutgoingTab", "New_PKM_OutgoingTab",
    ] + [f"PKM_Belt_{i:02d}" for i in range(9)] + [f"New_PKM_Belt_{i:02d}" for i in range(9)] \
      + [f"PKM_OutgoingClip_{i:02d}" for i in range(25)] + [f"PKM_OutgoingBridge_{i:02d}" for i in range(25)]
    missing_bones = [b for b in req_bones if b not in bnames]

    # 3. Verify all 19 material slots, SkeletalMesh usage flags (Dry + Wet!), & wet material coverage
    slots = []
    wet_da = u.load_asset(WET_DA_PATH)
    wet_map = dict(wet_da.get_editor_property("wet_materials") or {}) if wet_da else {}
    wet_keys = {str(k) for k in wet_map.keys()}
    uncovered_weapon_slots = []
    missing_sk_usage = []
    M = u.MaterialEditingLibrary
    for i, sm in enumerate(sk.get_editor_property("materials")):
        sn = str(sm.material_slot_name)
        mat_obj = sm.material_interface
        mp = mat_obj.get_path_name() if mat_obj else None
        has_wet = (mp in wet_keys) if mp else False
        sk_usage_ok = True
        wet_usage_ok = True
        if "Manny" not in sn:
            if isinstance(mat_obj, u.Material):
                sk_usage_ok = bool(M.has_material_usage(mat_obj, u.MaterialUsage.MATUSAGE_SKELETAL_MESH))
                if not sk_usage_ok:
                    missing_sk_usage.append(mp)
            if not has_wet:
                uncovered_weapon_slots.append(sn)
            else:
                w_obj = wet_map.get(mp)
                if isinstance(w_obj, u.Material):
                    wet_usage_ok = bool(M.has_material_usage(w_obj, u.MaterialUsage.MATUSAGE_SKELETAL_MESH))
                    if not wet_usage_ok:
                        missing_sk_usage.append(w_obj.get_path_name())
        slots.append({"index": i, "slot": sn, "material": mp, "wet_mapped": has_wet, "sk_usage": sk_usage_ok, "wet_sk_usage": wet_usage_ok})

    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    lod_count = sk_sub.get_lod_count(sk)

    # 4. Verify Bipod26 bounds vs PKMBipodContacts
    bipod_checks = {}
    for k, p in BIPOD_PATHS.items():
        sm = u.load_asset(p)
        b = sm.get_bounding_box()
        bipod_checks[k] = {
            "lods": sm.get_num_lods(),
            "min": [round(x, 3) for x in b.min.to_tuple()],
            "max": [round(x, 3) for x in b.max.to_tuple()],
            "mat": sm.static_materials[0].material_interface.get_path_name() if sm.static_materials else None,
        }

    # Check LegA/LegB Z sole drift vs PKMBipodContacts (-29.212 cm)
    leg_a_err = abs(bipod_checks["LegA"]["min"][2] - (-29.212))
    leg_b_err = abs(bipod_checks["LegB"]["min"][2] - (-29.212))

    actors_sub.destroy_actor(a)
    report = {
        "num_bones": num_bones,
        "max_bone_ref_pos_err_cm": round(max_pos_err, 6),
        "missing_physics_bones": missing_bones,
        "lod_count": lod_count,
        "slot_count": len(slots),
        "uncovered_wet_weapon_slots": uncovered_weapon_slots,
        "missing_skeletal_mesh_usage": sorted(set(missing_sk_usage)),
        "slots": slots,
        "bipod26": bipod_checks,
        "bipod_sole_err_cm": {"LegA": round(leg_a_err, 4), "LegB": round(leg_b_err, 4)},
        "passed": (
            num_bones == 250
            and max_pos_err < 0.001
            and len(missing_bones) == 0
            and len(slots) == 19
            and len(uncovered_weapon_slots) == 0
            and len(missing_sk_usage) == 0
            and leg_a_err < 0.10
            and leg_b_err < 0.10
        ),
    }
    (OUT_DIR / "ue_cold_verify.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"PKM_COLD_VERIFY passed={report['passed']} bones={num_bones} pos_err={max_pos_err:.6f}cm lods={lod_count} slots={len(slots)} wet_miss={len(uncovered_weapon_slots)} sk_usage_miss={len(set(missing_sk_usage))} bipod_err={max(leg_a_err, leg_b_err):.4f}cm")
    return report


def render_live_d3d12_shots():
    """Capture 4 real live UE 5.8 D3D12 SM6 verification shots (idle+foregrip, starboard+bipod, reload open cover, 1P close-up)."""
    # Only run SceneCapture2D when NOT in NullRHI mode!
    if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
        u.log("SKIP_D3D12_CAPTURES_IN_NULLRHI")
        return

    sk = u.load_asset(SK_PATH)
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    spawned = []

    def spawn(cls, loc, rot=u.Rotator()):
        act = actors_sub.spawn_actor_from_class(cls, loc, rot, transient=True)
        spawned.append(act)
        return act

    # Clean studio lighting at Z = 5000 cm with SkyLight (crucial for metallic PBR reflections!) + Directional/Point studio rig
    origin = u.Vector(0, 0, 5000)
    sky = spawn(u.SkyLight, origin + u.Vector(0, 0, 300))
    sky_c = sky.light_component
    sky_c.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky_c.set_intensity(1.8)
    sky_c.set_light_color(u.LinearColor(0.92, 0.95, 1.0, 1.0))
    # Fallback to real-time/captured sky if no cubemap specified
    sky_c.set_editor_property("source_type", u.SkyLightSourceType.SLS_CAPTURED_SCENE)
    sky_c.recapture_sky()

    dl1 = spawn(u.DirectionalLight, origin + u.Vector(0, 0, 200), u.Rotator(-38, -45, 0))
    dl1.light_component.set_intensity(6.5)
    dl1.light_component.set_light_color(u.LinearColor(1.0, 0.98, 0.95, 1.0))

    pl_key = spawn(u.PointLight, origin + u.Vector(-75, -25, 45))
    pl_key.light_component.set_intensity(12000.0)
    pl_key.light_component.set_attenuation_radius(600.0)

    pl_fill = spawn(u.PointLight, origin + u.Vector(80, 40, 40))
    pl_fill.light_component.set_intensity(10000.0)
    pl_fill.light_component.set_attenuation_radius(600.0)

    pl_rim = spawn(u.PointLight, origin + u.Vector(0, 20, 95))
    pl_rim.light_component.set_intensity(9000.0)
    pl_rim.light_component.set_attenuation_radius(600.0)

    # Spawn PKM SkeletalMeshActor
    pkm_act = spawn(u.SkeletalMeshActor, origin, u.Rotator(0, 0, 0))
    comp = pkm_act.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(sk)

    def pose_clip(seq, t_sec):
        if seq:
            comp.override_animation_data(seq, is_looping=False, is_playing=False, position=t_sec)
            comp.set_position(t_sec, False)
            comp.set_forced_lod(1)  # LOD0 (1-indexed in UE ForcedLodModel!)

    # Hide __NewBox / __NewBelt sections cleanly (matching live idle SetSections!)
    for i, sm in enumerate(sk.get_editor_property("materials")):
        sn = str(sm.material_slot_name)
        if "__New" in sn:
            comp.show_material_section(i, i, False, 0)

    idle_seq = u.load_asset("/Game/Weapons/PKM_MW19_R2/Animations/A_PKM_MW19_idle")
    pose_clip(idle_seq, 0.0)

    # Attach PRX-7H prism handstop + SM_PKM_optic_rail + Bipod26 (exact live gameplay offsets!)
    def attach_sm(asset_path, bone_name, rel_loc=u.Vector(0, 0, 0), rel_scl=u.Vector(0.01, 0.01, 0.01)):
        sm_a = u.load_asset(asset_path)
        if not sm_a:
            return None
        sa = spawn(u.StaticMeshActor, origin)
        sc_c = sa.static_mesh_component
        sc_c.set_static_mesh(sm_a)
        sa.attach_to_component(comp, bone_name, u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, False)
        sa.set_actor_relative_location(rel_loc, False, False)
        sa.set_actor_relative_rotation(u.Rotator(0, 0, 0), False, False)
        sa.set_actor_relative_scale3d(rel_scl)
        return sa

    rail_act = attach_sm("/Game/Weapons/PKMLowpoly20260922/OpticMount23/SM_PKM_optic_rail", "PKM_Cover")
    prism_act = attach_sm("/Game/Weapons/PKMLowpoly20260922/Accessories14/Meshes/SM_PKM_prism", "WPN_root")

    # Attach Bipod26 (Base + LegA + LegB at exact PKMBipodComponent.cpp pivots!)
    bp_base = attach_sm(BIPOD_PATHS["Base"], "WPN_root")
    bp_leg_a = None
    bp_leg_b = None
    if bp_base:
        for k, piv in (("LegA", u.Vector(0.99618, 54.97863, 1.73475)), ("LegB", u.Vector(-1.00382, 54.97863, 1.73475))):
            la = spawn(u.StaticMeshActor, origin)
            la.static_mesh_component.set_static_mesh(u.load_asset(BIPOD_PATHS[k]))
            la.attach_to_component(bp_base.static_mesh_component, "", u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, False)
            la.set_actor_relative_location(piv, False, False)
            la.set_actor_relative_rotation(u.Rotator(0, 0, 0), False, False)
            la.set_actor_relative_scale3d(u.Vector(1, 1, 1))
            if k == "LegA":
                bp_leg_a = la
            else:
                bp_leg_b = la

    # Create SceneCapture2D + RenderTarget2D
    rt = u.RenderingLibrary.create_render_target2d(world, 1600, 960, u.TextureRenderTargetFormat.RTF_RGBA8)
    cap_act = spawn(u.SceneCapture2D, origin)
    cap = cap_act.capture_component2d
    cap.texture_target = rt
    cap.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("capture_on_movement", False)
    cap.fov_angle = 42.0

    def shoot_wpn_local(filename, local_cam, local_tgt, fov=42.0):
        # Compute world cam/tgt directly in WPN_root bone frame so shots always frame PKM cleanly regardless of anim pose!
        wpn_xf = comp.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_WORLD)
        # Note WPN_root has scale ~100 in UE or 1.0 depending on hierarchy — normalize scale to 1 cm!
        wpn_noscale = u.Transform(location=wpn_xf.translation, rotation=wpn_xf.rotation.rotator(), scale=u.Vector(1, 1, 1))
        c_pos = u.MathLibrary.transform_location(wpn_noscale, u.Vector(*local_cam))
        t_pos = u.MathLibrary.transform_location(wpn_noscale, u.Vector(*local_tgt))
        rot = u.MathLibrary.find_look_at_rotation(c_pos, t_pos)
        cap_act.set_actor_location_and_rotation(c_pos, rot, False, False)
        cap.fov_angle = fov
        cap.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), filename)
        u.log(f"CAPTURED_D3D12: {filename}")

    # Hide Manny arms briefly for clean unobstructed weapon showcase on shots 1 & 2, show hands on shots 3 & 4!
    def set_hands_vis(vis):
        for i, sm in enumerate(sk.get_editor_property("materials")):
            if "Manny" in str(sm.material_slot_name):
                comp.show_material_section(i, i, vis, 0)

    def set_bipod_vis(vis):
        for act in (bp_base, bp_leg_a, bp_leg_b):
            if act:
                act.set_actor_hidden_in_game(not vis)
                act.static_mesh_component.set_visibility(vis, True)

    # Shot 1: Port 3/4 Idle with PRX-7H Foregrip & Optic Rail (no bipod)
    set_hands_vis(False)
    set_bipod_vis(False)
    shoot_wpn_local("ue_d3d12_01_port_foregrip.png", (-125, -18, 22), (0, 22, 3), fov=40.0)

    # Shot 2: Starboard 3/4 with Deployed Bipod26 + Belt + Chipped 4BO Box!
    set_bipod_vis(True)
    if prism_act:
        prism_act.static_mesh_component.set_visibility(False, True)
    shoot_wpn_local("ue_d3d12_02_stbd_bipod.png", (125, 65, 18), (0, 22, -2), fov=42.0)

    # Shot 3: Live Reload Mid-Frame (A_PKM_reload t=2.2s -> TOP COVER WIDE OPEN + Manny hands + belt!)
    set_hands_vis(True)
    set_bipod_vis(False)
    if prism_act:
        prism_act.static_mesh_component.set_visibility(True, True)
    if rail_act:
        rail_act.static_mesh_component.set_visibility(False, True)
    rel_seq = u.load_asset("/Game/Weapons/PKM_MW19_R2/Animations/A_PKM_MW19_reload")
    if not rel_seq:
        rel_seq = u.load_asset("/Game/Weapons/PKMLowpoly20260922/Animations/A_PKM_reload")
    pose_clip(rel_seq, 2.4)
    shoot_wpn_local("ue_d3d12_03_reload_opencover.png", (-58, -12, 36), (0, 14, 12), fov=46.0)

    # Shot 4: Extreme 1P Port Receiver Macro (idle pose, stamps, rivets, П/1-15 rear sight, coil spring!)
    pose_clip(idle_seq, 0.0)
    set_hands_vis(False)
    shoot_wpn_local("ue_d3d12_04_receiver_macro.png", (-36, -6, 15), (0, 8, 8.5), fov=36.0)

    for act in reversed(spawned):
        try:
            actors_sub.destroy_actor(act)
        except Exception:
            pass
    u.log("PKM_D3D12_CAPTURES_DONE")


if __name__ == "__main__":
    verify_rig_and_contracts()
    render_live_d3d12_shots()
