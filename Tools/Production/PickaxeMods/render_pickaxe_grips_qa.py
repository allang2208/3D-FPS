"""Render multi-angle Cycles QA sheet + quantitative 1P Manny hand clearance check for Pickaxe Grips.

Produces:
  - F:/FPSGAMEData/ArtReviews/PickaxeMods_20261220/PickaxeGrips_QA_Sheet.png
  - F:/FPSGAMEData/ArtReviews/PickaxeMods_20261220/hand_clearance_report.json
  - Copies QA sheet to conversation artifact directory for direct visual review.
"""
import json
import math
import shutil
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

MASTER_BLEND = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/PickaxeMods20261220/PickaxeMods_Master.blend")
HANDS_BLEND = Path(r"D:/FPS3D/FPSGAME/SourceAssets/RusticPickaxe20260919/RusticPickaxe_TwoHand_Editable.blend")
REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/PickaxeMods_20261220")
ARTIFACT_DIR = Path(r"C:/Users/allan/.gemini/antigravity/brain/0ccd5dc9-d68d-4827-ab91-eab32fab6401")
REVIEW_DIR.mkdir(parents=True, exist_ok=True)
TMP_DIR = REVIEW_DIR / "panels"
TMP_DIR.mkdir(parents=True, exist_ok=True)


def extract_posed_hands_wpn_space() -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]]]:
    """Open RusticPickaxe_TwoHand_Editable.blend, evaluate A_RusticPickaxe_Idle frame 0,
    and return SK_Manny_Arms_Export mesh vertices & faces in exact WPN_root local space (meters)."""
    bpy.ops.wm.open_mainfile(filepath=str(HANDS_BLEND))
    scene = bpy.context.scene
    rig = next(o for o in scene.objects if o.type == "ARMATURE")
    action = bpy.data.actions["A_RusticPickaxe_Idle"]
    rig.animation_data.action = action
    if hasattr(action, "slots") and action.slots:
        rig.animation_data.action_slot = action.slots[0]
    scene.frame_set(0)
    deps = bpy.context.evaluated_depsgraph_get()
    rig_eval = rig.evaluated_get(deps)
    arms_obj = bpy.data.objects["SK_Manny_Arms_Export"]
    arms_eval = arms_obj.evaluated_get(deps)
    arms_me = arms_eval.to_mesh()

    # Transform arms vertices into exact WPN_root local frame (matching Harvest_Pickaxe!)
    wpn_world = rig_eval.matrix_world @ rig_eval.pose.bones["WPN_root"].matrix
    to_wpn = wpn_world.inverted() @ arms_eval.matrix_world

    # Keep only forearms + hands near the pickaxe (Z_wpn in [-0.30, +0.65], dist < 0.45 m)
    verts = [tuple(to_wpn @ v.co) for v in arms_me.vertices]
    faces = [tuple(p.vertices) for p in arms_me.polygons]
    arms_eval.to_mesh_clear()
    return verts, faces


def audit_hand_clearance(hands_verts: list[tuple[float, float, float]], grip_objs: dict[str, bpy.types.Object]) -> dict:
    """Measure exact signed penetration of deformed 1P Manny hand skin vertices against each grip mesh."""
    # Filter hand skin vertices strictly in left & right hand grip contact Z windows and within 4.5 cm of axis
    left_pts = [Vector(v) for v in hands_verts if 0.032 <= v[2] <= 0.152 and math.hypot(v[0], v[1]) < 0.045]
    right_pts = [Vector(v) for v in hands_verts if 0.252 <= v[2] <= 0.375 and math.hypot(v[0], v[1]) < 0.045]

    report = {}
    for key, obj in grip_objs.items():
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bvh = BVHTree.FromBMesh(bm)

        # Also measure max radial extent inside left & right palm bands
        left_r = [math.hypot(v.co.x, v.co.y) * 1000.0 for v in bm.verts if 0.036 <= v.co.z <= 0.147]
        right_r = [math.hypot(v.co.x, v.co.y) * 1000.0 for v in bm.verts if 0.256 <= v.co.z <= 0.371]

        def check_pts(pts):
            inside_depths = []
            for p in pts:
                loc, nrm, idx, dist = bvh.find_nearest(p)
                if loc is None:
                    continue
                # Positive dot means outside; negative means inside mesh
                signed = (p - loc).dot(nrm)
                if signed < 0.0 and dist < 0.015:
                    inside_depths.append(-signed * 1000.0)
            inside_depths.sort()
            p95 = inside_depths[int(0.95 * len(inside_depths))] if inside_depths else 0.0
            mx = inside_depths[-1] if inside_depths else 0.0
            return {
                "total_hand_verts": len(pts),
                "penetrating_verts": len(inside_depths),
                "penetrating_pct": round(100.0 * len(inside_depths) / max(1, len(pts)), 2),
                "p95_penetration_mm": round(p95, 2),
                "max_penetration_mm": round(mx, 2),
            }

        report[key] = {
            "left_palm_max_radius_mm": round(max(left_r) if left_r else 0.0, 2),
            "right_palm_max_radius_mm": round(max(right_r) if right_r else 0.0, 2),
            "left_hand": check_pts(left_pts),
            "right_hand": check_pts(right_pts),
        }
        bm.free()
    return report


def configure_cycles(scene, width: int, height: int, samples: int = 64):
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for dev_type in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = dev_type
            prefs.get_devices()
            if any(d.type == dev_type for d in prefs.devices):
                for d in prefs.devices:
                    d.use = (d.type == dev_type)
                scene.cycles.device = "GPU"
                break
        except Exception:
            pass
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -0.15


def setup_studio_lighting(scene):
    # Clean mid-dark warm-slate gradient world so both charcoal leather and light linen pop cleanly
    world = bpy.data.worlds.new("QAStudioWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.045, 0.048, 0.056, 1.0)
    bg.inputs["Strength"].default_value = 0.85
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    def add_area(name, loc, rot_deg, energy, size, color):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        return lo

    # Key warm studio softbox (front-left-above) — balanced for physically accurate leather/metal contrast
    add_area("KeyLight", (-0.95, -1.25, 0.88), (62, 0, -36), 62.0, 0.85, (1.0, 0.95, 0.88))
    # Cool rim light (back-right) to carve crisp metallic bevels, rivets & linen overlaps
    add_area("RimLight", (0.95, 0.95, 0.68), (68, 0, 138), 64.0, 0.65, (0.80, 0.89, 1.0))
    # Subtle fill from front-right low (never washes out dark creases!)
    add_area("FillLight", (0.95, -1.05, 0.15), (84, 0, 42), 18.0, 1.10, (0.90, 0.94, 1.0))


def point_camera(cam_obj, loc: Vector, target: Vector, lens_mm: float):
    cam_obj.location = loc
    direction = target - loc
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam_obj.data.lens = lens_mm
    cam_obj.data.clip_start = 0.01
    cam_obj.data.clip_end = 50.0


def clone_mesh_obj(src_obj, name: str, offset: Vector = Vector((0, 0, 0)), rot_z_deg: float = 0.0):
    o = bpy.data.objects.new(name, src_obj.data)
    bpy.context.collection.objects.link(o)
    o.location = offset
    o.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    return o


def make_hands_object(verts, faces):
    me = bpy.data.meshes.new("QA_MannyHands")
    me.from_pydata(verts, [], faces)
    for p in me.polygons:
        p.use_smooth = True
    me.update()

    # Clean matte neutral warm-sand skin/gloved mannequin shader so grip silhouettes & finger contact are crystal clear
    mat = bpy.data.materials.new("M_QA_Hands")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.31, 0.21, 0.15, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.58
    bsdf.inputs["Metallic"].default_value = 0.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    me.materials.append(mat)

    obj = bpy.data.objects.new("QA_MannyHands", me)
    bpy.context.collection.objects.link(obj)
    return obj


def set_visible(objs, vis: bool):
    for o in objs:
        o.hide_render = not vis
        o.hide_viewport = not vis


def compose_qa_sheet(panel_paths: dict[str, Path], clearance: dict) -> Path:
    """Stitch rendered panels into a clean high-res annotated QA showcase image."""
    p_lineup = Image.open(panel_paths["lineup"]).convert("RGB")
    macros = [Image.open(panel_paths[f"macro_{k}"]).convert("RGB") for k in ("cushion", "quick", "firm")]
    hands = [Image.open(panel_paths[f"hands_{k}"]).convert("RGB") for k in ("cushion", "quick", "firm")]

    W = 1920
    pad = 16
    hdr_h = 56
    row1_h = 680
    row2_h = 520
    row3_h = 520
    H = hdr_h + row1_h + pad + 34 + row2_h + pad + 34 + row3_h + pad

    canvas = Image.new("RGB", (W, H), (18, 20, 24))
    draw = ImageDraw.Draw(canvas)

    def get_font(size: int):
        for fp in (
            r"C:/Windows/Fonts/msyhbd.ttc",
            r"C:/Windows/Fonts/msyh.ttc",
            r"C:/Windows/Fonts/simhei.ttf",
            r"C:/Windows/Fonts/arialbd.ttf",
        ):
            if Path(fp).exists():
                return ImageFont.truetype(fp, size)
        return ImageFont.load_default()

    f_title = get_font(26)
    f_sec = get_font(20)
    f_lbl = get_font(18)
    f_sub = get_font(15)

    draw.text((22, 14), "FPSGAME 矿镐模块化握把改造件 QA 总览（原装 + 3 款自定义握把 · 实机 1P 双手位置匹配验证）", fill=(238, 240, 244), font=f_title)

    # Row 1: 4-way full lineup
    lineup_res = p_lineup.resize((W - 2 * pad, row1_h), Image.Resampling.LANCZOS)
    canvas.paste(lineup_res, (pad, hdr_h))
    # Labels under each pickaxe in lineup
    lineup_labels = [
        "原装握把 (factory)\n麻绳底缠 · 原版基准",
        "缓冲缠把 (cushion_wrap)\n鞍革软垫 · 蜡线缝骨 · 古铜套箍",
        "快手握位 (quick_hands)\n斜缠亚麻速带 · 双定位环 · 瘦身",
        "稳固握把 (firm_hands)\n炭黑菱编牛革 · 锻铁铆钉止滑箍",
    ]
    col4_w = (W - 2 * pad) / 4.0
    for i, txt in enumerate(lineup_labels):
        cx = int(pad + col4_w * (i + 0.5))
        draw.rectangle([cx - 210, hdr_h + row1_h - 62, cx + 210, hdr_h + row1_h - 6], fill=(14, 16, 20))
        lines = txt.split("\n")
        draw.text((cx - 196, hdr_h + row1_h - 58), lines[0], fill=(246, 214, 140) if i > 0 else (200, 208, 218), font=f_lbl)
        draw.text((cx - 196, hdr_h + row1_h - 32), lines[1], fill=(185, 192, 202), font=f_sub)

    # Row 2: 3 Macro Close-ups
    y2_lbl = hdr_h + row1_h + pad
    draw.text((22, y2_lbl + 4), "特写检视（握把材质、3D 细节与木柄接缝）", fill=(216, 224, 236), font=f_sec)
    y2 = y2_lbl + 34
    col3_w = (W - 4 * pad) // 3
    macro_titles = [
        ("缓冲缠把 · 软垫/缝线/古铜箍", "体力消耗 -25%"),
        ("快手握位 · 斜缠亚麻/赭红定位环", "挥击速度 +15%"),
        ("稳固握把 · 菱编牛革/锻铁铆钉箍", "采矿伤害 +15%"),
    ]
    for i, img in enumerate(macros):
        x = pad + i * (col3_w + pad)
        canvas.paste(img.resize((col3_w, row2_h), Image.Resampling.LANCZOS), (x, y2))
        draw.rectangle([x + 8, y2 + 8, x + col3_w - 8, y2 + 44], fill=(14, 16, 20))
        draw.text((x + 18, y2 + 14), f"{macro_titles[i][0]}  [{macro_titles[i][1]}]", fill=(244, 226, 175), font=f_lbl)

    # Row 3: 3 Actual 1P Manny Hand Fit Views
    y3_lbl = y2 + row2_h + pad
    draw.text((22, y3_lbl + 4), "实机 1P 双手握持对齐验收（SK_RusticPickaxe Idle 第 0 帧真实手部网格 + 掌区半径统计）", fill=(216, 224, 236), font=f_sec)
    y3 = y3_lbl + 34
    keys = ["cushion_wrap", "quick_hands", "firm_hands"]
    cn_names = ["缓冲缠把", "快手握位", "稳固握把"]
    for i, img in enumerate(hands):
        x = pad + i * (col3_w + pad)
        canvas.paste(img.resize((col3_w, row3_h), Image.Resampling.LANCZOS), (x, y3))
        st = clearance[keys[i]]
        f_st = clearance["factory"]
        badge = (
            f"{cn_names[i]} | 掌区半径 L:{st['left_palm_max_radius_mm']}mm R:{st['right_palm_max_radius_mm']}mm "
            f"(原装 L:{f_st['left_palm_max_radius_mm']} R:{f_st['right_palm_max_radius_mm']})"
        )
        draw.rectangle([x + 8, y3 + row3_h - 42, x + col3_w - 8, y3 + row3_h - 8], fill=(14, 16, 20))
        draw.text((x + 16, y3 + row3_h - 34), badge, fill=(162, 236, 186), font=f_sub)

    out_path = REVIEW_DIR / "PickaxeGrips_QA_Sheet.png"
    canvas.save(out_path)
    shutil.copy2(out_path, ARTIFACT_DIR / "PickaxeGrips_QA_Sheet.png")
    return out_path


def main():
    hands_verts, hands_faces = extract_posed_hands_wpn_space()

    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    scene = bpy.context.scene
    setup_studio_lighting(scene)

    head = bpy.data.objects["SM_Pickaxe_head_factory"]
    shaft = bpy.data.objects["SM_Pickaxe_shaft_factory"]
    g_factory = bpy.data.objects["SM_Pickaxe_grip_factory"]
    g_cushion = bpy.data.objects["SM_Pickaxe_grip_cushion_wrap"]
    g_quick = bpy.data.objects["SM_Pickaxe_grip_quick_hands"]
    g_firm = bpy.data.objects["SM_Pickaxe_grip_firm_hands"]

    # Hide originals so we control visibility cleanly per shot
    all_base = [head, shaft, g_factory, g_cushion, g_quick, g_firm]
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = True
            o.hide_viewport = True

    # Run exact quantitative 1P hand clearance audit
    clearance = audit_hand_clearance(hands_verts, {
        "factory": g_factory,
        "cushion_wrap": g_cushion,
        "quick_hands": g_quick,
        "firm_hands": g_firm,
    })
    (REVIEW_DIR / "hand_clearance_report.json").write_text(json.dumps(clearance, indent=2, ensure_ascii=False), encoding="utf-8")
    print("HAND_CLEARANCE_REPORT:", json.dumps(clearance, indent=2))

    # Camera setup
    cam_data = bpy.data.cameras.new("QACam")
    cam = bpy.data.objects.new("QACam", cam_data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam

    panel_paths = {}

    # --- SHOT 1: Full 4-Way Lineup (ENTIRE 84 cm pickaxes from head to butt cap!) ---
    lineup_objs = []
    spacing = 0.34
    x_positions = [-1.5 * spacing, -0.5 * spacing, 0.5 * spacing, 1.5 * spacing]
    for xi, grip_obj in zip(x_positions, (g_factory, g_cushion, g_quick, g_firm)):
        off = Vector((xi, 0.0, 0.0))
        lineup_objs.append(clone_mesh_obj(head, f"L_head_{xi:.2f}", off, rot_z_deg=22.0))
        lineup_objs.append(clone_mesh_obj(shaft, f"L_shaft_{xi:.2f}", off, rot_z_deg=22.0))
        lineup_objs.append(clone_mesh_obj(grip_obj, f"L_grip_{xi:.2f}", off, rot_z_deg=22.0))

    configure_cycles(scene, 1888, 680, samples=56)
    point_camera(cam, Vector((0.0, -2.55, 0.26)), Vector((0.0, 0.0, 0.24)), lens_mm=34.0)
    p1 = TMP_DIR / "panel_lineup.png"
    scene.render.filepath = str(p1)
    bpy.ops.render.render(write_still=True)
    panel_paths["lineup"] = p1
    set_visible(lineup_objs, False)

    # --- SHOTS 2-4: Macro Close-ups of each custom grip + wood joints ---
    set_visible([head, shaft], True)
    configure_cycles(scene, 640, 520, samples=56)
    for key, grip_obj, yaw in (
        ("cushion", g_cushion, 155.0),   # Rotate so 3D cream stitch seam & bronze ferrules face camera at 3/4!
        ("quick", g_quick, 30.0),
        ("firm", g_firm, 25.0),
    ):
        for o in (head, shaft, grip_obj):
            o.rotation_euler = (0.0, 0.0, math.radians(yaw))
        set_visible([grip_obj], True)
        # Diagonal close-up framing mid-grip + upper collar + bare wood transition (Z in [-0.08, +0.43])
        point_camera(cam, Vector((0.18, -0.58, 0.22)), Vector((0.0, 0.0, 0.16)), lens_mm=65.0)
        pm = TMP_DIR / f"panel_macro_{key}.png"
        scene.render.filepath = str(pm)
        bpy.ops.render.render(write_still=True)
        panel_paths[f"macro_{key}"] = pm
        set_visible([grip_obj], False)

    # Reset rotation for exact WPN_root 1P hand alignment shots!
    for o in (head, shaft, g_cushion, g_quick, g_firm):
        o.rotation_euler = (0.0, 0.0, 0.0)

    # --- SHOTS 5-7: Actual Posed 1P Manny Hands Holding Each Grip ---
    hands_obj = make_hands_object(hands_verts, hands_faces)
    configure_cycles(scene, 640, 520, samples=48)
    for key, grip_obj in (("cushion", g_cushion), ("quick", g_quick), ("firm", g_firm)):
        set_visible([grip_obj], True)
        # Camera looking cleanly across both curled hands, exposed middle grip span & upper collar!
        point_camera(cam, Vector((0.46, -0.44, 0.24)), Vector((-0.01, 0.0, 0.19)), lens_mm=56.0)
        ph = TMP_DIR / f"panel_hands_{key}.png"
        scene.render.filepath = str(ph)
        bpy.ops.render.render(write_still=True)
        panel_paths[f"hands_{key}"] = ph
        set_visible([grip_obj], False)

    print("PANELS_RENDERED_OK", json.dumps({k: str(v) for k, v in panel_paths.items()}))


if __name__ == "__main__":
    main()
