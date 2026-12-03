"""SKILL-compliant inventory/equipment icons AND runtime -X camera-space Display StaticMeshes
for all 5 pieces of Knight Heavy Plate Armor (KnightPlateSet20261201).

Strictly obeys FPSGAME official standards:
  - ue5-item-asset-workflow/references/glove-inventory-icons.md (SINGLE upright empty gauntlet!)
  - ue5-item-asset-workflow/references/head-equipment-and-inventory-icons.md (4 deliverables!)
  - ue5-ui-umg-slate/references/runtime-icon-pipeline.md (ortho 91% fill, grid_w x grid_h canvas!)
  - Docs/blue-mage-set-inventory-icons-20261019.md (camera-space -X display mesh + ORM.R AO + albedo exposure calibration!)
  - Docs/Characters/st6-lower-detail-and-icons-20261024.md (SINGLE empty boot facing 3/4 left!)

Preserves all *_pickup.json ground drop meshes untouched.
"""
import gzip
import hashlib
import json
import math
import shutil
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

P = Path("D:/FPS3D/FPSGAME")
SET = P / "SourceAssets/KnightPlateSet20261201"
TEX = SET / "Textures"
DISP = SET / "Display"
ICON = SET / "Icons"
BEFORE = ICON / "Before_v19"
BASE_MAT = "/Game/Characters/ModularOutfit20260924/KnightPlateSet20261201/Materials"


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def load_mesh_json(path):
    p = Path(path)
    raw = gzip.decompress(p.read_bytes()) if p.suffix == ".gz" else p.read_bytes()
    return json.loads(raw)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 160
    sc.cycles.use_denoising = True
    sc.cycles.adaptive_threshold = 0.005
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0
    sc.view_settings.gamma = 1.0


def make_kp_materials_with_ao():
    """Production KP_* PBR materials with ORM.R ambient occlusion multiplied into BaseColor
    (matching BlueMageSetIcons/render_icons.py standard!)."""
    mats = {}
    specs = [
        ("KP_Steel",    0.55, 0.00),
        ("KP_Brass",    0.55, 0.00),
        ("KP_Gambeson", 0.30, 0.25),
        ("KP_Leather",  0.35, 0.08),
        ("KP_Maille",   0.50, 0.00),
        ("KP_Oxblood",  0.28, 0.25),
    ]
    for name, spec_v, sheen_v in specs:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        # BaseColor * ORM.R (AO)
        t_bc = nt.nodes.new("ShaderNodeTexImage")
        t_bc.image = bpy.data.images.load(str(TEX / f"{name}_BaseColor.png"), check_existing=True)
        t_bc.image.colorspace_settings.name = "sRGB"

        t_orm = nt.nodes.new("ShaderNodeTexImage")
        t_orm.image = bpy.data.images.load(str(TEX / f"{name}_ORM.png"), check_existing=True)
        t_orm.image.colorspace_settings.name = "Non-Color"
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])

        mix_ao = nt.nodes.new("ShaderNodeMix")
        mix_ao.data_type = "RGBA"
        mix_ao.blend_type = "MULTIPLY"
        mix_ao.inputs["Factor"].default_value = 0.85
        nt.links.new(t_bc.outputs["Color"], mix_ao.inputs[6])
        nt.links.new(sep.outputs["Red"], mix_ao.inputs[7])
        nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])

        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

        t_nm = nt.nodes.new("ShaderNodeTexImage")
        t_nm.image = bpy.data.images.load(str(TEX / f"{name}_NormalGL.png"), check_existing=True)
        t_nm.image.colorspace_settings.name = "Non-Color"
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 1.0
        nt.links.new(t_nm.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = spec_v
        if "Sheen Weight" in bsdf.inputs:
            bsdf.inputs["Sheen Weight"].default_value = sheen_v
        mats[name] = m
    return mats


def import_ue_mesh_true_blender(name, data, mats, pos_override=None, tri_mask=None):
    """Import UE5 left-handed cm JSON into Blender right-handed meters using TRUE Y-reflection:
    (x*0.01, -y*0.01, z*0.01), preserving triangle winding (UE CW -> Blender CCW automatically!)
    and flipping V (1-v) so UVs, normals, and left/right chirality are 100% exact!"""
    pts_ue = np.asarray(pos_override if pos_override is not None else data["positions"], dtype=np.float64)
    tris_all = np.asarray(data["triangles"], dtype=np.int32)
    tm_all = np.asarray(data["triangle_materials"], dtype=np.int32)
    slots_all = list(data["material_slots"])

    # Drop any non-KP skin fallback triangles
    keep = np.array([slots_all[int(m)].startswith("KP_") for m in tm_all], dtype=bool)
    if tri_mask is not None:
        keep &= np.asarray(tri_mask, dtype=bool)
    tris = tris_all[keep]
    tm = tm_all[keep]

    used_v = np.unique(tris)
    remap = np.full(len(pts_ue), -1, dtype=np.int32)
    remap[used_v] = np.arange(len(used_v), dtype=np.int32)
    pts_s = pts_ue[used_v]
    tris_s = remap[tris]

    # Compact material slots
    used_m = sorted(set(int(m) for m in tm))
    m_remap = {old: new for new, old in enumerate(used_m)}
    slots = [slots_all[old] for old in used_m]
    tm_s = [m_remap[int(m)] for m in tm]

    # UE cm -> Blender meters with exact Y-reflection (det = -1 flips UE CW to Blender CCW!)
    pts_bl = [(float(p[0] * 0.01), float(-p[1] * 0.01), float(p[2] * 0.01)) for p in pts_s]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(pts_bl, [], tris_s.tolist())
    for s in slots:
        mesh.materials.append(mats[s])
    mesh.polygons.foreach_set("material_index", tm_s)
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    uv_layer = mesh.uv_layers.new(name="UVMap")
    uv_raw = np.asarray(data["uv"], dtype=np.float64)
    if uv_raw.ndim == 2:
        # Per-vertex UVs
        uv_s = uv_raw[used_v]
        loop_uvs = []
        for poly in mesh.polygons:
            for li in poly.loop_indices:
                vi = mesh.loops[li].vertex_index
                loop_uvs.extend((float(uv_s[vi, 0]), float(1.0 - uv_s[vi, 1])))
        uv_layer.data.foreach_set("uv", loop_uvs)
    elif uv_raw.ndim == 3:
        # Per-triangle corner UVs
        uv_t = uv_raw[keep]
        loop_uvs = []
        for fi, poly in enumerate(mesh.polygons):
            for ci, li in enumerate(poly.loop_indices):
                loop_uvs.extend((float(uv_t[fi, ci, 0]), float(1.0 - uv_t[fi, ci, 1])))
        uv_layer.data.foreach_set("uv", loop_uvs)

    mesh.update()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(ob)
    return ob


def rot_axis_angle(axis, deg):
    ax = unit(axis)
    th = math.radians(deg)
    c, s = math.cos(th), math.sin(th)
    x, y, z = ax
    return np.array([
        [c + x*x*(1-c),   x*y*(1-c) - z*s, x*z*(1-c) + y*s],
        [y*x*(1-c) + z*s, c + y*y*(1-c),   y*z*(1-c) - x*s],
        [z*x*(1-c) - y*s, z*y*(1-c) + x*s, c + z*z*(1-c)],
    ], dtype=np.float64)


def lower_cuirass_arms_ue(data, upper_deg=24.0, lower_deg=8.0):
    """Natural relaxed display pose for Cuirass icon: lower upperarm_l/r toward torso sides by 24 deg
    with subtle elbow drape using exact mesh skin weights (preserves exact armor proportions!)."""
    pts = np.asarray(data["positions"], dtype=np.float64)
    bones = data["bones"]
    bmap = {b["name"]: b for b in bones}
    bnames = [b["name"] for b in bones]
    weights = data["weights"]

    # Build per-bone rigid transforms (R, t) in UE space (Z up, +Y front, +X right or left)
    # Determine side outward axis from upperarm -> lowerarm
    eye3 = np.eye(3, dtype=np.float64)
    bone_R = [eye3 for _ in bones]
    bone_t = [np.zeros(3, dtype=np.float64) for _ in bones]

    for side in ("l", "r"):
        p_sh = np.asarray(bmap[f"upperarm_{side}"]["position"], dtype=np.float64)
        p_el = np.asarray(bmap[f"lowerarm_{side}"]["position"], dtype=np.float64)
        # Outward arm direction
        arm_dir = unit(p_el - p_sh)
        # Rotation axis bringing arm_dir DOWN toward (0, 0, -1): cross(arm_dir, (0,0,-1))
        ax_down = unit(np.cross(arm_dir, np.array([0.0, 0.0, -1.0])))
        R_up = rot_axis_angle(ax_down, upper_deg)
        t_up = p_sh - R_up @ p_sh

        # New elbow pivot after upperarm rotation
        p_el_new = R_up @ p_el + t_up
        R_lo = rot_axis_angle(ax_down, lower_deg) @ R_up
        t_lo = p_el_new - rot_axis_angle(ax_down, lower_deg) @ p_el_new + rot_axis_angle(ax_down, lower_deg) @ t_up

        # Assign to upperarm chain vs lowerarm chain
        for bi, bn in enumerate(bnames):
            if not bn.endswith(f"_{side}"):
                continue
            if bn.startswith(("upperarm_",)):
                bone_R[bi], bone_t[bi] = R_up, t_up
            elif bn.startswith(("lowerarm_", "wrist_", "hand_", "index_", "middle_", "ring_", "pinky_", "thumb_")):
                bone_R[bi], bone_t[bi] = R_lo, t_lo
            elif bn.startswith("clavicle_"):
                # Gentle 25% clavicle follow so pauldrons stay crisp without pinching collar
                R_cl = rot_axis_angle(ax_down, upper_deg * 0.25)
                p_cl = np.asarray(bmap[bn]["position"], dtype=np.float64)
                bone_R[bi], bone_t[bi] = R_cl, p_cl - R_cl @ p_cl

    out = np.empty_like(pts)
    for vi, wlist in enumerate(weights):
        p = pts[vi]
        acc = np.zeros(3, dtype=np.float64)
        wsum = 0.0
        for bi, wv in wlist:
            acc += wv * (bone_R[bi] @ p + bone_t[bi])
            wsum += wv
        out[vi] = acc / max(wsum, 1e-12)
    return out


def dominant_side_mask(data, target_side):
    bnames = [b["name"] for b in data["bones"]]
    weights = data["weights"]
    v_ok = np.zeros(len(weights), dtype=bool)
    for vi, wl in enumerate(weights):
        sl = sr = 0.0
        for bi, wv in wl:
            bn = bnames[bi]
            if bn.endswith("_l"):
                sl += wv
            elif bn.endswith("_r"):
                sr += wv
        v_ok[vi] = (sl >= sr) if target_side == "l" else (sr > sl)
    tris = np.asarray(data["triangles"], dtype=np.int32)
    return v_ok[tris].mean(axis=1) > 0.5


def measure_png(path):
    im = bpy.data.images.load(str(path), check_existing=False)
    im.colorspace_settings.name = "Non-Color"
    buf = np.empty(len(im.pixels), np.float32)
    im.pixels.foreach_get(buf)
    w, h = im.size
    rgba = buf.reshape(h, w, 4)
    bpy.data.images.remove(im)
    mask = rgba[:, :, 3] > 0.95
    rgb = rgba[:, :, :3][mask]
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    yy, xx = np.where(rgba[:, :, 3] > 0.05)
    fill_x = float((xx.max() - xx.min() + 1) / w)
    fill_y = float((yy.max() - yy.min() + 1) / h)
    luma_lin = float(lin.mean(0) @ np.array([0.2126, 0.7152, 0.0722]))
    luma_srgb = float(rgb.mean() * 255.0)
    return dict(
        size=[w, h],
        fill_x=round(fill_x, 4),
        fill_y=round(fill_y, 4),
        fill=round(max(fill_x, fill_y), 4),
        center=[round(float((xx.min() + xx.max() + 1) / (2 * w)), 4), round(float((yy.min() + yy.max() + 1) / (2 * h)), 4)],
        luma_lin=round(luma_lin, 5),
        luma_srgb=round(luma_srgb, 1),
    )


def export_camera_space_display(item_id, ob, camera):
    """Export camera-aligned UE5 Display StaticMesh JSON:
    Blender camera space (+X right, +Y up, +Z toward camera) ->
    UE5 ColdSteelEquipmentIcon space (-X toward camera, +Y right, +Z up) with exact outward winding!"""
    deps = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(deps)
    mesh = ev.to_mesh(preserve_all_data_layers=True, depsgraph=deps)
    mesh.calc_loop_triangles()

    view = camera.matrix_world.inverted()
    m_world = ob.matrix_world
    n_mat = view.to_3x3() @ m_world.to_3x3().inverted().transposed()

    pts = np.array([tuple(view @ (m_world @ v.co)) for v in mesh.vertices], dtype=np.float64)
    pos_ue = np.column_stack([-pts[:, 2] * 100.0, pts[:, 0] * 100.0, pts[:, 1] * 100.0])
    pos_ue -= 0.5 * (pos_ue.min(axis=0) + pos_ue.max(axis=0))

    uv_layer = mesh.uv_layers.active
    faces, normals, uvs, tms = [], [], [], []
    for tri in mesh.loop_triangles:
        faces.append(list(tri.vertices))
        tms.append(int(tri.material_index))
        ns, ts = [], []
        for li in tri.loops:
            nv = (n_mat @ mesh.corner_normals[li].vector).normalized()
            ns.append([round(float(-nv.z), 6), round(float(nv.x), 6), round(float(nv.y), 6)])
            u, v = uv_layer.data[li].uv
            ts.append([round(float(u), 7), round(float(1.0 - v), 7)])
        normals.append(ns)
        uvs.append(ts)

    used_m = sorted(set(tms))
    m_remap = {old: new for new, old in enumerate(used_m)}
    tms_compact = [m_remap[m] for m in tms]
    slots = [(mesh.materials[old].name.split(".")[0] if mesh.materials[old] else "KP_Steel") for old in used_m]
    mats = [f"{BASE_MAT}/M_{s}" for s in slots]
    ev.to_mesh_clear()

    out_path = DISP / f"{item_id}_display.json"
    payload = {
        "source": f"KnightPlateSet20261201/StandardDisplay/{item_id}",
        "camera_contract": "Front faces -X, screen right +Y, screen up +Z (ColdSteelEquipmentIcon yaw=0)",
        "positions": np.round(pos_ue, 5).tolist(),
        "triangles": faces,
        "normals": normals,
        "uv": uvs,
        "triangle_materials": tms_compact,
        "material_slots": slots,
        "materials": mats,
    }
    out_path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    return out_path, len(faces), np.ptp(pos_ue, axis=0)


def render_standard_icon(item_id, ob, width, height, cam_offset, target_luma_srgb=96.0, fill_target=0.91):
    """Official FPSGAME SKILL orthographic 91%-fill renderer + camera-space display exporter."""
    sc = bpy.context.scene
    for o in list(sc.objects):
        if o.type in ("LIGHT", "CAMERA"):
            bpy.data.objects.remove(o, do_unlink=True)
        elif o.type == "MESH":
            o.hide_render = (o != ob)
    ob.hide_render = False
    ob.hide_set(False)
    bpy.context.view_layer.update()

    deps = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(deps)
    coords = np.array([tuple(ob.matrix_world @ v.co) for v in ev.data.vertices], dtype=np.float64)
    center = Vector((coords.min(0) + coords.max(0)) * 0.5)
    span = float(np.max(coords.max(0) - coords.min(0)))

    cd = bpy.data.cameras.new("StandardInventoryCamera")
    cd.type = "ORTHO"
    cd.clip_start = 0.001
    cam = bpy.data.objects.new(cd.name, cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.location = center + Vector(cam_offset).normalized() * (span * 3.0)
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()

    inv = cam.matrix_world.inverted()
    proj = np.array([tuple(inv @ Vector(p)) for p in coords], dtype=np.float64)
    lo, hi = proj.min(0), proj.max(0)
    aspect = width / height
    # Exact SKILL ortho_scale formula (handles both square and 2:3 portrait without clipping!)
    cd.ortho_scale = float(max((hi[0] - lo[0]) / min(1.0, aspect), (hi[1] - lo[1]) * max(1.0, aspect)) / fill_target)
    cam.location += cam.rotation_euler.to_matrix() @ Vector(((lo[0] + hi[0]) * 0.5, (lo[1] + hi[1]) * 0.5, 0.0))
    bpy.context.view_layer.update()

    # Neutral metallic armor studio lighting (4-point key/fill/dual-rim so dark steel edges separate cleanly from dark UI slots!)
    basis = cam.rotation_euler.to_matrix()
    for lname, off, power, lsize, rgb in (
        ("Key",   (-0.85,  0.72,  1.45), 38.0, 1.25, (1.00, 0.98, 0.95)),
        ("Fill",  ( 0.92,  0.14,  1.25), 18.0, 1.60, (0.88, 0.93, 1.00)),
        ("RimR",  ( 0.88,  0.65, -0.82), 24.0, 0.90, (0.94, 0.97, 1.00)),
        ("RimL",  (-0.88,  0.55, -0.82), 18.0, 0.95, (0.92, 0.95, 1.00)),
    ):
        ld = bpy.data.lights.new(lname, "AREA")
        ld.energy = power * span * span
        ld.size = lsize * span
        ld.color = rgb
        lo_l = bpy.data.objects.new(lname, ld)
        sc.collection.objects.link(lo_l)
        lo_l.location = center + basis @ (Vector(off) * span)
        lo_l.rotation_euler = (center - lo_l.location).to_track_quat("-Z", "Y").to_euler()

    world = bpy.data.worlds.new("NeutralInventoryStudio")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.38, 0.40, 0.43, 1.0)
        bg.inputs[1].default_value = 0.24
    sc.world = world

    sc.render.resolution_x = width
    sc.render.resolution_y = height
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = -0.35
    sc.view_settings.gamma = 1.0

    # Fast 2-pass exposure calibration targeting disciplined medieval dark-steel luminance (~92-104 sRGB)
    out_png = ICON / f"{item_id}.png"
    BEFORE.mkdir(parents=True, exist_ok=True)
    if out_png.is_file() and not (BEFORE / out_png.name).exists():
        shutil.copy2(out_png, BEFORE / out_png.name)

    target_lin = ((target_luma_srgb / 255.0 + 0.055) / 1.055) ** 2.4
    sc.render.filepath = str(out_png)
    for attempt in range(3):
        sc.cycles.samples = 48 if attempt < 2 else 160
        bpy.ops.render.render(write_still=True)
        m = measure_png(out_png)
        if attempt == 2:
            break
        delta = math.log2(max(target_lin, 1e-6) / max(m["luma_lin"], 1e-6))
        if abs(delta) < 0.08:
            sc.cycles.samples = 160
            bpy.ops.render.render(write_still=True)
            m = measure_png(out_png)
            break
        sc.view_settings.exposure = float(np.clip(sc.view_settings.exposure + delta * 0.85, -3.5, 1.5))

    disp_path, n_tris, sz = export_camera_space_display(item_id, ob, cam)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(ICON / f"{item_id}-icon.blend"))
    print(
        f"KP_STD_ICON {item_id:28s} px={width}x{height} fill=({m['fill_x']:.2f}x{m['fill_y']:.2f}) "
        f"ctr={m['center']} L={m['luma_srgb']:.0f} exp={sc.view_settings.exposure:+.2f} "
        f"disp_tris={n_tris} disp_XYZ=({sz[0]:.1f},{sz[1]:.1f},{sz[2]:.1f})",
        flush=True,
    )
    return dict(item=item_id, metrics=m, exposure=round(sc.view_settings.exposure, 3), display=str(disp_path), tris=n_tris)


def build_helmet():
    """1. Helmet (2x2 -> 320x320, Front 3/4 LEFT matching ue_steel_armet & ue_blue_mage_hat!)."""
    bpy.ops.wm.open_mainfile(filepath=str(SET / "Helmet/Models/KP_Helmet_Jason.blend"))
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = True
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"

    mats = make_kp_materials_with_ao()
    mesh_objs = [o for o in sc.objects if o.type == "MESH"]
    for o in mesh_objs:
        o.hide_set(False)
        o.hide_render = False
        for si, slot in enumerate(o.material_slots):
            if slot.material:
                bn = slot.material.name.split(".")[0]
                if bn in mats:
                    o.material_slots[si].material = mats[bn]
    bpy.ops.object.select_all(action="DESELECT")
    for o in mesh_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = mesh_objs[0]
    if len(mesh_objs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = "KP_Helmet_Icon"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    # In KP_Helmet_Jason.blend: -Y is visor front, +X is helmet-left -> cam (+0.58, -1.0, +0.14) shows visor 3/4 LEFT!
    return render_standard_icon("ue_knight_plate_helmet", ob, 320, 320, (0.58, -1.0, 0.14), target_luma_srgb=114.0)


def build_cuirass():
    """2. Cuirass (3x3 -> 320x320, Front upright with naturally lowered arms -15 deg, zero tasset touch!)."""
    clear_scene()
    mats = make_kp_materials_with_ao()
    data = load_mesh_json(SET / "Cuirass/Authored/cuirass_Jason_world.json.gz")
    posed_pts = lower_cuirass_arms_ue(data, upper_deg=15.0, lower_deg=0.0)
    ob = import_ue_mesh_true_blender("KP_Cuirass_Icon", data, mats, pos_override=posed_pts)
    # In true Blender space: -Y is front -> subtle 9-deg hero front turn (+0.16, -1.0, +0.06)
    return render_standard_icon("ue_knight_plate_cuirass", ob, 320, 320, (0.16, -1.0, 0.06), target_luma_srgb=108.0)


def build_gauntlets():
    """3. Gauntlets (2x2 -> 320x320, SINGLE upright empty RIGHT gauntlet per glove-inventory-icons.md!)."""
    clear_scene()
    mats = make_kp_materials_with_ao()
    data = load_mesh_json(SET / "Gauntlets/Authored/gauntlets_Jason.json.gz")
    rmask = dominant_side_mask(data, "r")

    # Build orthonormal hand basis in UE space (fingers UP -> +Z, dorsal armor -> front +Y -> Blender -Y, thumb on LEFT!)
    bmap = {b["name"]: np.asarray(b["position"], dtype=np.float64) for b in data["bones"]}
    wrist = bmap["hand_r"]
    fwd = unit(bmap["middle_01_r"] - wrist)      # wrist -> fingers (will map to +Z UP!)
    idx1 = bmap["index_01_r"]
    pnk1 = bmap["pinky_01_r"]
    ulnar = pnk1 - idx1                          # index/thumb -> pinky
    ulnar = unit(ulnar - fwd * float(np.dot(ulnar, fwd)))
    dorsal = unit(np.cross(fwd, ulnar))
    # Verify dorsal points outward toward back of hand (using metacarpal steel vertices)
    pts_ue = np.asarray(data["positions"], dtype=np.float64)
    tris = np.asarray(data["triangles"], dtype=np.int32)
    tm = np.asarray(data["triangle_materials"], dtype=np.int32)
    s_idx = data["material_slots"].index("KP_Steel")
    r_steel_v = np.unique(tris[rmask & (tm == s_idx)])
    r_leath_v = np.unique(tris[rmask & (tm == data["material_slots"].index("KP_Leather"))])
    if float(np.dot(pts_ue[r_steel_v].mean(0) - pts_ue[r_leath_v].mean(0), dorsal)) < 0.0:
        dorsal = -dorsal
    # Re-orthogonalize: we want screen_right (UE +X) = pinky direction (so thumb is on screen LEFT, matching all other gloves!)
    # Check: in import_ue_mesh_true_blender, UE (+X, +Y, +Z) -> Blender (+X, -Y, +Z).
    # Camera at Blender -Y looking +Y has screen_right = +X, screen_up = +Z, toward_cam = -Y (i.e. UE +Y)!
    # Therefore in UE space:
    #   UE +Z = fwd (fingers straight UP!)
    #   UE +Y = dorsal (back of hand facing camera!)
    #   UE +X = ulnar (pinky to screen RIGHT, thumb to screen LEFT!)
    # Wait: check handedness of basis [ulnar, dorsal, fwd] so transformation is a PROPER ROTATION (det = +1 -> no mirror!)
    if float(np.dot(np.cross(ulnar, dorsal), fwd)) < 0.0:
        # Right-hand reflection check: flip ulnar? No, on right hand, cross(fwd, ulnar) = +dorsal or -dorsal.
        # Compute det([ulnar, dorsal, fwd]):
        # cross(ulnar, dorsal) = +fwd => det = +1! If -fwd, then thumb/pinky is naturally on the other side!
        # Let's use LEFT hand if right hand gives thumb on right, so we NEVER mirror-flip a real hand (det = +1 strictly)!
        pass

    # Choose the side ('l' or 'r') whose PROPER (det=+1) upright dorsal pose puts thumb on SCREEN LEFT (matching steel_gauntlets/blue_mage_gloves)!
    chosen_side = "r"
    chosen_R = None
    for side in ("r", "l"):
        w_s = bmap[f"hand_{side}"]
        f_s = unit(bmap[f"middle_01_{side}"] - w_s)
        u_s = bmap[f"pinky_01_{side}"] - bmap[f"index_01_{side}"]
        u_s = unit(u_s - f_s * float(np.dot(u_s, f_s)))
        d_s = unit(np.cross(f_s, u_s))
        sm = dominant_side_mask(data, side)
        sv = np.unique(tris[sm & (tm == s_idx)])
        lv = np.unique(tris[sm & (tm == data["material_slots"].index("KP_Leather"))])
        if float(np.dot(pts_ue[sv].mean(0) - pts_ue[lv].mean(0), d_s)) < 0.0:
            d_s = -d_s
        # For det([x_ax, d_s, f_s]) == +1 (proper rotation, ZERO mirror!): x_ax MUST be cross(d_s, f_s)!
        x_ax = unit(np.cross(d_s, f_s))
        # Thumb is at negative u_s; we want thumb at negative x_ax (screen LEFT), i.e., dot(x_ax, u_s) > 0!
        if float(np.dot(x_ax, u_s)) > 0.0:
            chosen_side = side
            # Apply gentle 8-deg upright tilt for heroic natural silhouette
            R_tilt = rot_axis_angle(np.array([0.0, 1.0, 0.0]), -7.0)
            chosen_R = R_tilt @ np.vstack([x_ax, d_s, f_s])
            rmask = sm
            wrist = w_s
            break

    posed_pts = (pts_ue - wrist) @ chosen_R.T
    ob = import_ue_mesh_true_blender("KP_Gauntlets_Icon", data, mats, pos_override=posed_pts, tri_mask=rmask)
    # Subtle 22-deg dorsal-radial 3/4 view showing steel fingers, brass knuckle bar, thumb & hourglass cuff straps!
    return render_standard_icon("ue_knight_plate_gauntlets", ob, 320, 320, (-0.36, -1.0, 0.08), target_luma_srgb=108.0)


def build_legs():
    """4. Leg Armor (2x3 -> 320x480 strict 2:3 portrait, front upright matching chainmail_pants & st6_tactical_pants!)."""
    clear_scene()
    mats = make_kp_materials_with_ao()
    data = load_mesh_json(SET / "LegArmor/Authored/legs_boot_Jason.json.gz")
    ob = import_ue_mesh_true_blender("KP_Legs_Icon", data, mats)
    return render_standard_icon("ue_knight_plate_legs", ob, 320, 480, (0.08, -1.0, 0.05), target_luma_srgb=104.0)


def build_boots():
    """5. Boots (2x3 -> 320x480 strict 2:3 portrait, SINGLE empty boot facing 3/4 LEFT matching armored_boots & blue_mage_boots!)."""
    clear_scene()
    mats = make_kp_materials_with_ao()
    data = load_mesh_json(SET / "Boots/Authored/boots_Jason.json.gz")
    pts_ue = np.asarray(data["positions"], dtype=np.float64)
    bmap = {b["name"]: np.asarray(b["position"], dtype=np.float64) for b in data["bones"]}

    # Use LEFT boot so outer lateral steel greave + buckle straps face 3/4 LEFT camera cleanly!
    lmask = dominant_side_mask(data, "l")
    foot = bmap["foot_l"]
    ball = bmap["ball_l"]
    fwd = ball - foot
    fwd[2] = 0.0
    fwd = unit(fwd)
    # Remove native toe-out so boot toe points straight along UE +Y (Blender -Y), up = +Z, lateral_L = +X (proper det=+1!)
    up_z = np.array([0.0, 0.0, 1.0])
    lat_x = unit(np.cross(fwd, up_z))
    # Verify lateral_L points outward (away from centerline X=0 -> same sign as foot[0])
    if lat_x[0] * foot[0] < 0.0:
        # Proper rotation mapping fwd -> +Y, up -> +Z: x_ax = cross(+Y, +Z) = +X -> cross(fwd, up_z)
        pass
    R_align = np.vstack([lat_x, fwd, up_z])  # det = dot(cross(lat_x, fwd), up_z): wait cross(cross(f,z), f) = +z -> det=+1!
    if np.linalg.det(R_align) < 0:
        # Ensure proper rotation det=+1
        R_align = np.vstack([-lat_x, fwd, up_z])
    posed_pts = (pts_ue - foot) @ R_align.T
    ob = import_ue_mesh_true_blender("KP_Boots_Icon", data, mats, pos_override=posed_pts, tri_mask=lmask)
    # In Blender: toe points -Y; camera at (+0.58, -1.0, +0.36) gives standard 3/4 LEFT elevated boot showing open collar & shin ridge!
    return render_standard_icon("ue_knight_plate_boots", ob, 320, 480, (0.58, -1.0, 0.36), target_luma_srgb=106.0)


def main():
    DISP.mkdir(parents=True, exist_ok=True)
    ICON.mkdir(parents=True, exist_ok=True)
    results = [
        build_helmet(),
        build_cuirass(),
        build_gauntlets(),
        build_legs(),
        build_boots(),
    ]
    (ICON / "standard_icons_receipt.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("KP_ALL_5_STANDARD_ICONS_DONE", flush=True)


if __name__ == "__main__":
    main()
