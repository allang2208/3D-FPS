"""Shared Blender 5.1 EEVEE PBR Studio Scene Builder for FPSGAME QJB-201 V7+Dual-Rails + True UE5 V9 Bare Hands (R2).
R2 Upgrades:
  - Separated 2-part right-side folding charging handle: `LMG201_ChargeBase` (`WPN_ChargingHandle`)
    + `LMG201_ChargeLever` (`WPN_BoltCatch` 82 deg unfolding serrated lever)!
  - Separated 14 cartridges (`LMG201_Belt_00..13`) + 14 independent steel links (`LMG201_Belt_Link_00..13`)
    for both Old & New belts (matching `LMG201BeltLayout.h` & `LMG201BeltDynamics.cpp` 1:1)!
"""
from pathlib import Path
import json, math
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
WORK = BASE / "Work" / HERE.name
MODEL_DIR = WORK / "Model"
MAPS_DIR = MODEL_DIR / "Maps"
V9_NPZ_PATH = BASE / "Work/DE50XReview_R51_20261217/V9.npz"
SKIN_DIR = BASE / "SourceAssets/BareSkinV9M4_20261017/Work"

BASE_PARTS = [
    "WPN_root",
    "LMG201_Cover",
    "LMG201_ChargeBase",
    "LMG201_ChargeLever",
    "LMG201_Trigger",
    "LMG201_BipodBase",
    "LMG201_BipodLegA",
    "LMG201_BipodLegB",
    "LMG201_Mag40",
    "New_LMG201_Mag40",
    "LMG201_Drum75",
    "New_LMG201_Drum75",
    "LMG201_Box",
    "New_LMG201_Box",
]
OLD_BELT_PARTS = [f"LMG201_Belt_{i:02d}" for i in range(14)]
OLD_LINK_PARTS = [f"LMG201_Belt_Link_{i:02d}" for i in range(14)]
NEW_BELT_PARTS = [f"New_LMG201_Belt_{i:02d}" for i in range(14)]
NEW_LINK_PARTS = [f"New_LMG201_Belt_Link_{i:02d}" for i in range(14)]
PART_NAMES = BASE_PARTS + OLD_BELT_PARTS + OLD_LINK_PARTS + NEW_BELT_PARTS + NEW_LINK_PARTS + ["Camera"]
PART_IDX = {n: i for i, n in enumerate(PART_NAMES)}
CAM_IDX = len(PART_NAMES) - 1

# Visibility group index matching compute_part_visibility() [0..9] (-1 = always visible):
#   0: Mag40, 1: New_Mag40, 2: Drum75, 3: New_Drum75,
#   4: OldBox, 5: OldBelt(non-recycle), 6: NewBox, 7: NewBelt(non-recycle),
#   8: OldRecycle(Cell10/Link13 — hidden during reload per LMG201BeltDynamics.cpp:89,179),
#   9: NewRecycle(Cell10/Link13 — hidden during reload).
def vis_group_for_part(pname):
    if pname == "LMG201_Mag40": return 0
    if pname == "New_LMG201_Mag40": return 1
    if pname == "LMG201_Drum75": return 2
    if pname == "New_LMG201_Drum75": return 3
    if pname == "LMG201_Box": return 4
    if pname in ("LMG201_Belt_10", "LMG201_Belt_Link_13"): return 8
    if pname.startswith("LMG201_Belt_"): return 5
    if pname == "New_LMG201_Box": return 6
    if pname in ("New_LMG201_Belt_10", "New_LMG201_Belt_Link_13"): return 9
    if pname.startswith("New_LMG201_Belt_"): return 7
    return -1


def set_fov_4x3(cam_data, fov_4x3_deg):
    rad43 = math.radians(fov_4x3_deg)
    vfov = 2.0 * math.atan(math.tan(rad43 * 0.5) * 0.75)
    hfov169 = 2.0 * math.atan(math.tan(vfov * 0.5) * (16.0 / 9.0))
    cam_data.lens_unit = "FOV"
    cam_data.sensor_fit = "HORIZONTAL"
    cam_data.angle = hfov169


def look_at_cam(eye, tgt, up=(0.0, 0.0, 1.0)):
    eye = np.asarray(eye, dtype="d")
    tgt = np.asarray(tgt, dtype="d")
    up = np.asarray(up, dtype="d")
    f = tgt - eye; f /= max(np.linalg.norm(f), 1e-8)
    r = np.cross(f, up); r /= max(np.linalg.norm(r), 1e-8)
    u = np.cross(r, f)
    M = np.eye(4, dtype="d")
    M[:3, 0] = r; M[:3, 1] = u; M[:3, 2] = -f; M[:3, 3] = eye
    return M


def _configure_world_and_lights(sc):
    sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    sc.view_settings.exposure = 0.24

    world = bpy.data.worlds.new("QJB201_StudioWorld")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg_cam = nt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs[0].default_value = (0.042, 0.056, 0.074, 1.0)
    bg_cam.inputs[1].default_value = 1.0

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (0.06, 0.07, 0.09, 1.0)
    ramp.color_ramp.elements[1].position = 0.50; ramp.color_ramp.elements[1].color = (0.42, 0.47, 0.54, 1.0)
    e2 = ramp.color_ramp.elements.new(0.80); e2.color = (1.38, 1.42, 1.48, 1.0)
    e3 = ramp.color_ramp.elements.new(0.96); e3.color = (0.64, 0.70, 0.78, 1.0)
    bg_refl = nt.nodes.new("ShaderNodeBackground"); bg_refl.inputs[1].default_value = 1.35

    lp = nt.nodes.new("ShaderNodeLightPath")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg_refl.inputs["Color"])
    nt.links.new(lp.outputs["Is Camera Ray"], mix_sh.inputs["Fac"])
    nt.links.new(bg_refl.outputs["Background"], mix_sh.inputs[1])
    nt.links.new(bg_cam.outputs["Background"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])

    for name, loc, tgt, energy, size, color in [
        ("KeySoftbox",  (-65.0, -45.0, 95.0),  (8.0, 38.0, -8.0), 300000.0, 70.0, (1.00, 0.95, 0.90)),
        ("FillSoftbox", ( 80.0,  20.0, 55.0),  (8.0, 38.0, -8.0), 205000.0, 85.0, (0.86, 0.93, 1.00)),
        ("RimTop",      ( 15.0, 125.0, 75.0),  (8.0, 35.0, -8.0), 260000.0, 65.0, (0.98, 0.99, 1.00)),
        ("UnderBounce", (  5.0,  30.0, -65.0), (8.0, 35.0, -8.0),  95000.0, 90.0, (0.84, 0.90, 0.98)),
    ]:
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy; ld.size = size; ld.color = color
        lo = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def _make_pbr_mat(mk, mat_specs):
    m = bpy.data.materials.new(f"M_QJB201_{mk}")
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled"); bs.location = (180, 0)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (460, 0)
    nt.links.new(bs.outputs[0], out.inputs["Surface"])

    if mk in mat_specs:
        bc_n, nm_n, orm_n = mat_specs[mk]
        t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = bpy.data.images.load(str(MAPS_DIR / bc_n), check_existing=True); t_bc.image.colorspace_settings.name = "sRGB"
        t_om = nt.nodes.new("ShaderNodeTexImage"); t_om.image = bpy.data.images.load(str(MAPS_DIR / orm_n), check_existing=True); t_om.image.colorspace_settings.name = "Non-Color"
        t_nm = nt.nodes.new("ShaderNodeTexImage"); t_nm.image = bpy.data.images.load(str(MAPS_DIR / nm_n), check_existing=True); t_nm.image.colorspace_settings.name = "Non-Color"
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t_om.outputs[0], sep.inputs[0])
        mix_ao = nt.nodes.new("ShaderNodeMix"); mix_ao.data_type = "RGBA"; mix_ao.blend_type = "MULTIPLY"; mix_ao.inputs["Factor"].default_value = 0.72
        nt.links.new(t_bc.outputs[0], mix_ao.inputs[6])
        nt.links.new(sep.outputs[0], mix_ao.inputs[7])
        nt.links.new(mix_ao.outputs[2], bs.inputs["Base Color"])
        nt.links.new(sep.outputs[1], bs.inputs["Roughness"])
        nt.links.new(sep.outputs[2], bs.inputs["Metallic"])
        nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.0
        nt.links.new(t_nm.outputs[0], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])
    elif mk == "BeltCase":
        bs.inputs["Base Color"].default_value = (0.72, 0.56, 0.24, 1.0); bs.inputs["Metallic"].default_value = 0.92; bs.inputs["Roughness"].default_value = 0.26
    elif mk == "BeltCopper":
        bs.inputs["Base Color"].default_value = (0.68, 0.34, 0.16, 1.0); bs.inputs["Metallic"].default_value = 0.92; bs.inputs["Roughness"].default_value = 0.24
    else:
        bs.inputs["Base Color"].default_value = (0.12, 0.13, 0.14, 1.0); bs.inputs["Metallic"].default_value = 0.85; bs.inputs["Roughness"].default_value = 0.42
    return m


def _make_v9_skin_material():
    m = bpy.data.materials.new("M_V9_BareSkin")
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled"); bs.location = (180, 0)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (480, 0)
    nt.links.new(bs.outputs[0], out.inputs["Surface"])

    t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = bpy.data.images.load(str(SKIN_DIR / "T_M4SkinV9_Colour.png"), check_existing=False); t_bc.image.colorspace_settings.name = "sRGB"
    hsv = nt.nodes.new("ShaderNodeHueSaturation"); hsv.inputs["Saturation"].default_value = 1.06; hsv.inputs["Value"].default_value = 0.62
    nt.links.new(t_bc.outputs[0], hsv.inputs["Color"])
    tint = nt.nodes.new("ShaderNodeMix"); tint.data_type = "RGBA"; tint.blend_type = "MULTIPLY"; tint.inputs["Factor"].default_value = 1.0; tint.inputs[7].default_value = (1.0, 0.93, 0.89, 1.0)
    nt.links.new(hsv.outputs[0], tint.inputs[6]); nt.links.new(tint.outputs[2], bs.inputs["Base Color"])

    t_ms = nt.nodes.new("ShaderNodeTexImage"); t_ms.image = bpy.data.images.load(str(SKIN_DIR / "T_M4SkinV9_Masks.png"), check_existing=False); t_ms.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = 0.46; mr.inputs["To Max"].default_value = 0.74
    nt.links.new(t_ms.outputs[0], sep.inputs[0]); nt.links.new(sep.outputs[1], mr.inputs[0]); nt.links.new(mr.outputs[0], bs.inputs["Roughness"])
    bs.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bs.inputs: bs.inputs["Specular IOR Level"].default_value = 0.32
    if "Subsurface Weight" in bs.inputs:
        bs.inputs["Subsurface Weight"].default_value = 0.14
        if "Subsurface Scale" in bs.inputs: bs.inputs["Subsurface Scale"].default_value = 0.45
    t_nm = nt.nodes.new("ShaderNodeTexImage"); t_nm.image = bpy.data.images.load(str(SKIN_DIR / "normal_gl16.png"), check_existing=False); t_nm.image.colorspace_settings.name = "Non-Color"
    nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.05
    nt.links.new(t_nm.outputs[0], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])
    return m


def _build_v9_hands_mesh():
    me_npz = np.load(V9_NPZ_PATH)
    co = me_npz["co"].astype("f"); vi = me_npz["vi"].astype("i"); tri = me_npz["tri"].astype("i"); uv = me_npz["uv"].astype("f")
    mesh = bpy.data.meshes.new("V9_BareArms_Mesh")
    mesh.from_pydata(co.tolist(), [], vi[tri].tolist())
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    uv_l = mesh.uv_layers.new(name="UVMap")
    uv_l.data.foreach_set("uv", uv[tri.ravel()].ravel())
    mesh.update()
    mesh.materials.append(_make_v9_skin_material())
    ob = bpy.data.objects.new("V9_BareArms", mesh)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def build_qjb201_scene(res_x=1152, res_y=648, samples=12, model_scale=1.0):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    _configure_world_and_lights(sc)
    sc.render.resolution_x = res_x; sc.render.resolution_y = res_y; sc.render.resolution_percentage = 100
    if hasattr(sc.eevee, "taa_render_samples"):
        sc.eevee.taa_render_samples = samples

    pmeta = json.loads((WORK / "parts_meta.json").read_text(encoding="utf8"))
    mat_specs = pmeta["mat_specs"]
    mesh_list = json.loads((MODEL_DIR / "mesh.json").read_text(encoding="utf8"))
    body_npz = np.load(MODEL_DIR / "body.npz")

    mat_cache = {}
    def get_mat(mk):
        if mk not in mat_cache:
            mat_cache[mk] = _make_pbr_mat(mk, mat_specs)
        return mat_cache[mk]

    by_part = {}
    for idx, (pname, mk, nv, nt) in enumerate(mesh_list):
        by_part.setdefault(pname, []).append((idx, mk))

    parts = {}
    vis_groups = {}
    for pname, chunks in by_part.items():
        if pname not in PART_IDX:
            continue
        all_p, all_u, all_t, all_mi = [], [], [], []
        part_mats = []
        off = 0
        for cid, mk in chunks:
            P = body_npz[f"p_{cid}"].astype("f4") * model_scale
            U = body_npz[f"u_{cid}"].astype("f4")
            T = body_npz[f"t_{cid}"].astype("i4") + off
            mi = len(part_mats); part_mats.append(get_mat(mk))
            all_p.append(P); all_u.append(U); all_t.append(T)
            all_mi.append(np.full(len(T), mi, dtype="i4"))
            off += len(P)
        V_arr = np.vstack(all_p); U_arr = np.vstack(all_u); T_arr = np.vstack(all_t); M_arr = np.concatenate(all_mi)
        me = bpy.data.meshes.new(f"Mesh_{pname}")
        me.from_pydata(V_arr.tolist(), [], T_arr.tolist())
        me.polygons.foreach_set("use_smooth", [True] * len(T_arr))
        me.polygons.foreach_set("material_index", M_arr.tolist())
        uv_l = me.uv_layers.new(name="UVMap")
        uv_l.data.foreach_set("uv", U_arr[T_arr.ravel()].ravel())
        for m in part_mats:
            me.materials.append(m)
        me.update()
        ob = bpy.data.objects.new(pname, me)
        sc.collection.objects.link(ob)
        pidx = PART_IDX[pname]
        parts[pidx] = ob
        vis_groups[pidx] = vis_group_for_part(pname)

    hands = _build_v9_hands_mesh()
    cam_d = bpy.data.cameras.new("FP_Cam")
    cam_d.clip_start = 0.5; cam_d.clip_end = 5000.0
    cam = bpy.data.objects.new("FP_Cam", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam
    set_fov_4x3(cam_d, 78.0)

    return dict(scene=sc, parts=parts, vis_groups=vis_groups, hands=hands, cam=cam, model_scale=model_scale)


def apply_frame(ctx, hand_verts, actors_row, fov=78.0, custom_cam=None, vis_flags=None):
    ctx["hands"].data.vertices.foreach_set("co", np.ascontiguousarray(hand_verts, dtype=np.float32).ravel())
    ctx["hands"].data.update()
    for pidx, ob in ctx["parts"].items():
        ob.matrix_world = Matrix(actors_row[pidx].tolist())
        vg = ctx["vis_groups"][pidx]
        if vg >= 0 and vis_flags is not None:
            hide = not bool(vis_flags[vg])
            ob.hide_viewport = hide
            ob.hide_render = hide
    cam_m = custom_cam if custom_cam is not None else actors_row[CAM_IDX]
    ctx["cam"].matrix_world = Matrix(cam_m.tolist())
    set_fov_4x3(ctx["cam"].data, fov)
    bpy.context.view_layer.update()
