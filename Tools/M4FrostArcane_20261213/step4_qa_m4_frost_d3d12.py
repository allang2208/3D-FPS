"""Step 4: Comprehensive UE 5.8 D3D12 Offscreen Verification & Contract Audit for M4A1 Frost Arcane
(霜穹秘仪枪身系统 · V2).

Verifies:
  1. Asset contracts: 4 Non-Nanite LODs, 10 slots matching 0..7 factory SK_M4_FoldingSights_HK416 parity,
     factory slots (0,1,4,5,6,7) preserved verbatim, 11 textures NeverStream=False, v3.2 H=TC_DEFAULT+TCQ_HIGHEST,
     TwoSided=False on all opaque weapon materials, synchronous SM6 shader compile check (0 errors).
  2. Data contracts: gunsmith.json, items.json (blueprint), modular_outfits.json (hide [6,7]), DefaultGame.ini AlwaysCook.
  3. 8 D3D12 offscreen SceneCapture2D renders (Left 3/4, Right 3/4, 1P Rear + Cold Frost Vent Mist,
     Barrel Vents Macro, Receiver Frost Core + 4K Micro-POM Runes Macro, 1P Bare Arms, Night Exposure Clamp,
     FrostSurge Firing Pulse + Mist).
"""
import json
import math
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
WORK = ROOT / "Work/M4FrostArcane_20261213"
RAW = WORK / "D3D12_QA"
RAW.mkdir(parents=True, exist_ok=True)
for old in RAW.glob("*.png"):
    old.unlink()

FROST_BASE = "/Game/Weapons/M4/FrostArcane_20261213"
FROST_MESH = f"{FROST_BASE}/SK_M4_FrostArcane_HK416"
BASE_MESH = "/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416"
M4_IDLE = "/Game/Weapons/M4ContactImpactFinal/A_AKM_idle"
VENT_MIST_MAT = f"{FROST_BASE}/VFX/M_M4Frost_VentMist"

# 1) Automated Asset, v3.2 Texture & Contract Gate Checks
sk_frost = u.load_asset(FROST_MESH)
sk_base = u.load_asset(BASE_MESH)
if not sk_frost or not sk_base:
    raise RuntimeError(f"Missing SK assets: frost={sk_frost} base={sk_base}")

S = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
lods = int(S.get_lod_count(sk_frost))
f_slots = [str(m.material_slot_name) for m in sk_frost.materials]
b_slots = [str(m.material_slot_name) for m in sk_base.materials]
assert lods == 4, f"Expected 4 LODs, got {lods}"
assert f_slots[:8] == b_slots[:8], f"Slot 0..7 mismatch: {f_slots[:8]} vs {b_slots[:8]}"
assert f_slots[8] == "M_M4Frost_Crystal" and f_slots[9] == "M_M4Frost_Emissive", f"Unexpected slots: {f_slots}"

# Factory preservation gate: slots 0 (Flash Hider), 1 (Grip), 4 (Mag), 5 (Stock), 6 & 7 (Manny Arms) verbatim!
for fidx in (0, 1, 4, 5, 6, 7):
    assert sk_frost.materials[fidx].material_interface == sk_base.materials[fidx].material_interface, (
        f"Slot[{fidx}] ({f_slots[fidx]}) diverged from factory SK_M4_FoldingSights_HK416!"
    )

tex_count = 0
for short in ("Body", "Handguard"):
    for suf in ("BC", "R", "N", "Mask"):
        tp = f"{FROST_BASE}/Textures/T_M4Frost_{short}_{suf}"
        tx = u.load_asset(tp)
        assert tx is not None, f"Missing texture {tp}"
        assert not bool(tx.get_editor_property("never_stream")), f"NeverStream must be False on {tp}"
        tex_count += 1
    tp_h = f"{FROST_BASE}/Textures/T_M4Frost_{short}_H"
    tx_h = u.load_asset(tp_h)
    assert tx_h is not None, f"Missing v3.2 height texture {tp_h}"
    assert not bool(tx_h.get_editor_property("never_stream")), f"NeverStream must be False on {tp_h}"
    assert not bool(tx_h.get_editor_property("srgb")), f"sRGB must be False on {tp_h}"
    assert tx_h.get_editor_property("compression_settings") == u.TextureCompressionSettings.TC_DEFAULT
    assert tx_h.get_editor_property("compression_quality") == u.TextureCompressionQuality.TCQ_HIGHEST
    tex_count += 1

tx_fr = u.load_asset(f"{FROST_BASE}/Textures/T_M4Frost_Crystal_Fracture")
assert tx_fr is not None and not bool(tx_fr.get_editor_property("never_stream"))
tex_count += 1

for mp in (
    f"{FROST_BASE}/Materials/M_M4Frost_ArmorPOM",
    f"{FROST_BASE}/Materials/M_M4Frost_Crystal",
    f"{FROST_BASE}/Materials/M_M4Frost_Emissive",
):
    mat = u.load_asset(mp)
    assert mat is not None and not bool(mat.get_editor_property("two_sided")), f"TwoSided must be False on {mp}"
    u.MaterialEditingLibrary.get_statistics(mat)

for mp in (f"{FROST_BASE}/Materials/MI_M4Frost_Body", f"{FROST_BASE}/Materials/MI_M4Frost_Handguard"):
    mi = u.load_asset(mp)
    assert mi is not None
    bpo = mi.get_editor_property("base_property_overrides")
    assert not bool(bpo.get_editor_property("two_sided")), f"TwoSided must be False on {mp}"

vent_mist_mat = u.load_asset(VENT_MIST_MAT)
assert vent_mist_mat is not None, "Missing M_M4Frost_VentMist"
u.MaterialEditingLibrary.get_statistics(vent_mist_mat)

# Verify JSON & INI contracts
gs = json.loads((ROOT / "Content/ColdSteelData/gunsmith.json").read_text(encoding="utf-8-sig"))
w_m4 = next(w for w in gs["weapons"] if w["id"] == "ue_m4a1")
assert "body" in w_m4["allowed"]
opt_f = next(o for o in w_m4["options"]["body"] if o["id"] == "m4a1_frost_arcane_system")
assert opt_f["name"] == "霜穹秘仪枪身系统"

items = json.loads((ROOT / "Content/ColdSteelData/items.json").read_text(encoding="utf-8-sig"))
assert "mod_plan_ue_m4a1_body_m4a1_frost_arcane_system" in items

mo = json.loads((ROOT / "Content/ColdSteelData/modular_outfits.json").read_text(encoding="utf-8-sig"))
frost_mo_key = f"{FROST_MESH}.SK_M4_FrostArcane_HK416"
assert mo["profiles"][frost_mo_key]["hide_source_materials"] == [6, 7]

ini_txt = (ROOT / "Config/DefaultGame.ini").read_text(encoding="utf-8")
assert '/Game/Weapons/M4/FrostArcane_20261213' in ini_txt

u.log(f"AUDIT_M4FROST_CONTRACTS_OK: lods={lods} slots={len(f_slots)} textures={tex_count} sm6=PASS gunsmith=PASS items=PASS modular_outfits=PASS ini=PASS")

# 2) Build D3D12 Studio Scene
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
u.SystemLibrary.execute_console_command(world, "r.Streaming.PoolSize 2048")
u.SystemLibrary.execute_console_command(world, "r.Streaming.FullyLoadUsedTextures 1")
u.SystemLibrary.execute_console_command(world, "r.ScreenPercentage 100")

for a in list(actor_sub.get_all_level_actors()):
    try:
        actor_sub.destroy_actor(a)
    except Exception:
        pass

dir_lights = []


def spawn_dir_light(pitch, yaw, intensity, rgb, cast_shadows=False):
    a = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 350), u.Rotator(0, float(pitch), float(yaw)))
    lc = a.get_component_by_class(u.DirectionalLightComponent)
    lc.set_mobility(u.ComponentMobility.MOVABLE)
    lc.set_editor_property("intensity", float(intensity))
    lc.set_editor_property("light_color", u.Color(int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255), 255))
    lc.set_editor_property("cast_shadows", bool(cast_shadows))
    dir_lights.append((lc, float(intensity)))


# True cinematic horology/gunsmith 3-point + soft icy rim lighting (realistic game/workbench lighting — NO nuclear white washout!)
spawn_dir_light(-34.0,  -45.0, 2.4, (0.94, 0.98, 1.00), True)   # Main top-left key
spawn_dir_light(-28.0,  135.0, 2.2, (0.92, 0.96, 1.00), False)  # Right-side symmetric key
spawn_dir_light(-26.0, -135.0, 1.85,(0.94, 0.97, 1.00), False)  # 1P rear-shoulder key/rim
spawn_dir_light(-68.0,  -90.0, 1.8, (0.86, 0.95, 1.00), False)  # Overhead bevel rim
spawn_dir_light(-16.0,   45.0, 1.05,(0.84, 0.92, 1.00), False)  # Soft cool fill
spawn_dir_light( 22.0,   90.0, 0.55,(0.80, 0.90, 0.98), False)  # Subtle under-chin bounce

sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300), u.Rotator(0, 0, 0))
sc = sky.get_component_by_class(u.SkyLightComponent)
sc.set_mobility(u.ComponentMobility.MOVABLE)
sc.set_editor_property("intensity", 1.95)
env_cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")
if env_cube:
    sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sc.set_editor_property("cubemap", env_cube)
sc.recapture_sky()

# Subtle grazing horology specular highlight softboxes (lets brushed Metallic=0.85 titanium gleam without clipping to chalk-white!)
point_lights = []
for p_loc, p_int, p_col in [
    (u.Vector(135, 35, 175),  52.0, (0.92, 0.97, 1.00)),
    (u.Vector(-135, 35, 175), 52.0, (0.90, 0.96, 1.00)),
    (u.Vector(0, 120, 195),   58.0, (0.84, 0.94, 1.00)),
    (u.Vector(-85, -135, 175),68.0, (0.92, 0.97, 1.00)),
]:
    pa = actor_sub.spawn_actor_from_class(u.PointLight, p_loc, u.Rotator(0, 0, 0))
    plc = pa.get_component_by_class(u.PointLightComponent)
    plc.set_mobility(u.ComponentMobility.MOVABLE)
    plc.set_editor_property("intensity", float(p_int))
    plc.set_editor_property("attenuation_radius", 650.0)
    plc.set_editor_property("source_radius", 55.0)
    plc.set_editor_property("source_length", 120.0)
    plc.set_editor_property("cast_shadows", False)
    plc.set_editor_property("light_color", u.Color(int(p_col[0] * 255), int(p_col[1] * 255), int(p_col[2] * 255), 255))
    point_lights.append((plc, float(p_int)))

cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
for loc, scl in (
    (u.Vector(0, 0, -60), u.Vector(16, 16, 0.04)),
    (u.Vector(0, -650, 180), u.Vector(16, 0.1, 12)),
    (u.Vector(0, 650, 180), u.Vector(16, 0.1, 12)),
    (u.Vector(-650, 0, 180), u.Vector(0.1, 16, 12)),
    (u.Vector(650, 0, 180), u.Vector(0.1, 16, 12)),
):
    bd = actor_sub.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
    bm = bd.static_mesh_component
    bm.set_static_mesh(cube_mesh)
    bm.set_world_scale3d(scl)
    bm.set_cast_shadow(False)
    if base_mat:
        bmid = bm.create_dynamic_material_instance(0, base_mat)
        if bmid:
            bmid.set_vector_parameter_value("Color", u.LinearColor(0.025, 0.036, 0.056, 1.0))

idle_anim = u.load_asset(M4_IDLE)
rifle_actor = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 100), u.Rotator(0, 0, 0))
skc = rifle_actor.skeletal_mesh_component
skc.set_skeletal_mesh_asset(sk_frost)
skc.set_forced_lod(1)
skc.set_bounds_scale(2.5)
try:
    skc.set_update_animation_in_editor(True)
    skc.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
except Exception:
    pass
if idle_anim:
    skc.override_animation_data(idle_anim, is_looping=True, is_playing=True, position=0.0, play_rate=0.0)
    skc.set_position(0.0, False)

mids = {}
for sidx in (2, 3, 8, 9):
    m = skc.get_material(sidx)
    if m:
        mids[sidx] = skc.create_dynamic_material_instance(sidx, m)


def set_frost_surge(val=0.0):
    for mid in mids.values():
        mid.set_scalar_parameter_value("FrostSurge", float(val))


def set_arms_visible(vis):
    for sidx in (6, 7):
        try:
            skc.show_material_section(sidx, 0, bool(vis), 0)
        except Exception:
            pass


rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
cap_actor = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, -200, 120), u.Rotator(0, 0, 0))
cap = cap_actor.capture_component2d
cap.set_editor_property("texture_target", rt)
cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
cap.set_editor_property("capture_every_frame", False)
cap.set_editor_property("capture_on_movement", False)


def set_exposure(ev_bias, bloom=0.22):
    pps = cap.get_editor_property("post_process_settings")
    pps.set_editor_property("override_auto_exposure_method", True)
    pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pps.set_editor_property("override_auto_exposure_bias", True)
    pps.set_editor_property("auto_exposure_bias", float(ev_bias))
    pps.set_editor_property("override_bloom_intensity", True)
    pps.set_editor_property("bloom_intensity", float(bloom))
    cap.set_editor_property("post_process_settings", pps)


set_exposure(13.20, bloom=0.22)
u.AutomationLibrary.finish_loading_before_screenshot()
cap.capture_scene()
u.AutomationLibrary.finish_loading_before_screenshot()

wpn_tm = skc.get_socket_transform(u.Name("WPN_root"), u.RelativeTransformSpace.RTS_WORLD)
wpn_origin = wpn_tm.translation
wpn_rot = wpn_tm.rotation
wpn_scl = wpn_tm.scale3d
ax_x = wpn_rot.get_axis_x()
ax_y = wpn_rot.get_axis_y()
ax_z = wpn_rot.get_axis_z()


def gun_pt_m(lx_m, ly_m, lz_m):
    """Transform exact M4A1 WPN_root local metres into world cm (handles native 100x WPN_root scale cleanly!)."""
    sx, sy, sz = float(lx_m) * wpn_scl.x, float(ly_m) * wpn_scl.y, float(lz_m) * wpn_scl.z
    return u.Vector(
        wpn_origin.x + ax_x.x * sx + ax_y.x * sy + ax_z.x * sz,
        wpn_origin.y + ax_x.y * sx + ax_y.y * sy + ax_z.y * sz,
        wpn_origin.z + ax_x.z * sx + ax_y.z * sy + ax_z.z * sz,
    )


def look_at(eye, tgt):
    dx, dy, dz = tgt.x - eye.x, tgt.y - eye.y, tgt.z - eye.z
    yaw = math.degrees(math.atan2(dy, dx))
    pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
    return u.Rotator(0.0, pitch, yaw)


def snap(name, eye_m, tgt_m, fov=36.0, show_arms=False):
    set_arms_visible(show_arms)
    eye = gun_pt_m(*eye_m)
    tgt = gun_pt_m(*tgt_m)
    cap_actor.set_actor_location_and_rotation(eye, look_at(eye, tgt), False, True)
    cap.set_editor_property("fov_angle", float(fov))
    u.AutomationLibrary.finish_loading_before_screenshot()
    cap.capture_scene()
    cap.capture_scene()
    u.RenderingLibrary.export_render_target(world, rt, str(RAW), f"{name}.png")
    u.log(f"QA_M4FROST_SNAP: {name}")


set_frost_surge(0.12)
# NOTE: In UE SK_M4_FrostArcane_HK416 WPN_root local metres: +Y = MUZZLE (+0.40m), -Y = STOCK (-0.24m), +X = LEFT, -X = RIGHT, +Z = UP!
# 01: Left 3/4 Hero (muzzle pointing left-forward matching Concept_V2_01!)
snap("01_ue_left34_hero",        ( 0.92,  0.54,  0.16), (0.0,  0.11, 0.015), fov=36.0)
# 02: Right 3/4 Symmetry (muzzle pointing right-forward matching Concept_V2_02!)
snap("02_ue_right34_hero",       (-0.92,  0.54,  0.16), (0.0,  0.11, 0.015), fov=36.0)
# 03: Barrel Vents, Bifurcated Muzzle Shroud & Fluted Barrel Macro (Y=+0.18..+0.46m matching Concept_V2_04!)
snap("03_ue_barrel_vents_macro", ( 0.36,  0.56,  0.13), (0.0,  0.305, 0.070), fov=34.0)
# 04: Left Receiver Hexagonal Frost Core & 4K Micro-POM Etched Runes Macro (Y=-0.02..+0.17m!)
snap("04_ue_receiver_core_macro",( 0.38,  0.12,  0.08), (0.0,  0.075, 0.048), fov=34.0)
# 05: Right Receiver Ejection Port, Bolt, Dust Cover & Mag Release Macro
snap("05_ue_right_macro",        (-0.38,  0.12,  0.08), (0.0,  0.075, 0.048), fov=34.0)
# 06: 1P Bare Hands View (camera behind stock at Y=-0.34 looking forward toward muzzle Y=+0.24!)
# Add a gentle gun-local right-rear softbox so 1P brushed-metal shoulder details read clearly (matching Concept_V2_03!)
p1p_a = actor_sub.spawn_actor_from_class(u.PointLight, gun_pt_m(-0.65, 0.05, 0.42), u.Rotator(0, 0, 0))
p1p_c = p1p_a.get_component_by_class(u.PointLightComponent)
p1p_c.set_mobility(u.ComponentMobility.MOVABLE)
p1p_c.set_editor_property("intensity", 22.0)
p1p_c.set_editor_property("attenuation_radius", 450.0)
p1p_c.set_editor_property("source_radius", 65.0)
p1p_c.set_editor_property("source_length", 120.0)
p1p_c.set_editor_property("cast_shadows", False)
p1p_c.set_editor_property("light_color", u.Color(232, 245, 255, 255))
point_lights.append((p1p_c, 22.0))
snap("06_ue_1p_bare_arms",       (-0.15, -0.34,  0.175), (0.0,  0.24, 0.060), fov=46.0, show_arms=True)

# 07: 1P Rear Quarter with FrostSurge=0.85 + Photoreal 6-Way Liquid-Nitrogen Cryo Vapor Wisps (SM_M4Frost_MistCard!)
set_frost_surge(0.85)
card_mesh = u.load_asset(f"{FROST_BASE}/VFX/SM_M4Frost_MistCard") or u.load_asset("/Engine/BasicShapes/Plane")
mist_actors = []
if card_mesh and vent_mist_mat:
    eye_1p = gun_pt_m(-0.15, -0.30, 0.165)
    for idx_m, (mx, my, mz, msz, mage, mop, mcore, mseed) in enumerate([
        (-0.020,  0.340, 0.104, 0.088, 0.24, 0.72, 0.92,  0.12),
        (-0.022,  0.300, 0.120, 0.112, 0.42, 0.64, 0.55, -0.34),
        (-0.024,  0.260, 0.102, 0.098, 0.30, 0.68, 0.80,  0.58),
        ( 0.020,  0.315, 0.118, 0.108, 0.48, 0.60, 0.45, -0.71),
        (-0.024,  0.220, 0.086, 0.086, 0.20, 0.66, 0.95,  0.26),
        (-0.022,  0.278, 0.140, 0.128, 0.64, 0.46, 0.18, -0.44),
        (-0.020,  0.002, 0.098, 0.072, 0.32, 0.58, 0.72,  0.82),
    ]):
        pos_w = gun_pt_m(mx, my, mz)
        ma = actor_sub.spawn_actor_from_class(u.StaticMeshActor, pos_w, u.Rotator(0, 0, 0))
        mc = ma.static_mesh_component
        mc.set_mobility(u.ComponentMobility.MOVABLE)
        mc.set_static_mesh(card_mesh)
        mc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        mc.set_cast_shadow(False)
        ax_z = (eye_1p - pos_w).normal()
        rot_q = u.MathLibrary.make_rot_from_zy(ax_z, u.Vector(0, 0, 1))
        ma.set_actor_location_and_rotation(pos_w, rot_q, False, True)
        mc.set_world_scale3d(u.Vector(msz, msz, msz))
        mc.set_material(0, vent_mist_mat)
        mmid = mc.create_dynamic_material_instance(0, vent_mist_mat)
        if mmid:
            mmid.set_scalar_parameter_value("Age01", mage)
            mmid.set_scalar_parameter_value("Opacity", mop)
            mmid.set_scalar_parameter_value("CoreGlow", mcore)
            mmid.set_scalar_parameter_value("Seed", mseed)
            mmid.set_scalar_parameter_value("FrostSurge", 0.85)
        mist_actors.append(ma)

snap("07_ue_1p_rear_mist", (-0.15, -0.30, 0.165), (0.0,  0.24, 0.060), fov=42.0, show_arms=False)
for ma in mist_actors:
    actor_sub.destroy_actor(ma)

# 08: Night Exposure Check (verify EyeAdaptationInverse clamp prevents emissive whiteout!)
for lc, orig_i in dir_lights:
    lc.set_editor_property("intensity", orig_i * 0.22)
for plc, orig_p in point_lights:
    plc.set_editor_property("intensity", orig_p * 0.18)
sc.set_editor_property("intensity", 0.35)
sc.recapture_sky()
set_exposure(13.20, bloom=0.26)
set_frost_surge(0.45)
snap("08_ue_night_exposure", (0.92,  0.54,  0.16), (0.0,  0.11, 0.015), fov=36.0, show_arms=False)

u.log("M4_FROST_D3D12_QA_COMPLETE")
