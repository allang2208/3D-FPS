r"""Step 4A — CPU Cycles 4K PBR Photoreal Gunsmith Icon Renderer for ALL 13 Bespoke Pistol Grip Surfaces!

Renders all 13 pistol-specific grip panels (M1911 x3, G18 x3, Pit Viper 2011 x4 incl. VIP Scales, RSH-12 x3)
at 1152x1152 RGBA transparent PNG using CPU Cycles (12 threads, 40 samples + OpenImageDenoise, zero GPU VRAM contention!)
with each grip's REAL 4K BaseColor + ORM + NormalGL maps and angled 3/4 studio lighting showcasing the CNC bevel border,
grip-rake-parallel anti-slip pattern, brushed steel screw bushings, and VIP bronze pinstripe + Viper Crest!
"""
import json, math, struct, sys
from pathlib import Path
import numpy as np
import bpy
from mathutils import Vector, Matrix

SCRIPT_DIR = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\PistolGripSurfaces_20261226")
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from cad_grip_core import REF_DIR, MODEL_DIR, GripFrame

RAW_DIR = MODEL_DIR / "IconsRaw"
RAW_DIR.mkdir(parents=True, exist_ok=True)
frames_json = json.loads((REF_DIR / "grip_3d_frames.json").read_text(encoding="utf-8"))


def load_lp_bin_to_blender(bin_path: Path, name: str):
    data = bin_path.read_bytes()
    nv, nt = struct.unpack_from("<II", data, 0)
    off = 8
    pos_ue = np.frombuffer(data, dtype="<f4", count=nv * 3, offset=off).reshape(nv, 3).copy(); off += nv * 12
    nrm_ue = np.frombuffer(data, dtype="<f4", count=nv * 3, offset=off).reshape(nv, 3).copy(); off += nv * 12
    uv_ue  = np.frombuffer(data, dtype="<f4", count=nv * 2, offset=off).reshape(nv, 2).copy(); off += nv * 8
    tris   = np.frombuffer(data, dtype="<u4", count=nt * 3, offset=off).reshape(nt, 3).copy()

    verts = [(float(p[0] * 10.0), float(-p[1] * 10.0), float(p[2] * 10.0)) for p in pos_ue]
    faces = [(int(t[0]), int(t[1]), int(t[2])) for t in tris]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    uv_layer = me.uv_layers.new(name="UVMap")
    uv_data = uv_layer.data
    for poly in me.polygons:
        poly.use_smooth = True
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            uv_data[li].uv = (float(uv_ue[vi, 0]), float(1.0 - uv_ue[vi, 1]))
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj


def build_pbr_material(name: str, tex_dir: Path, prefix: str):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def load_img(suffix, colorspace):
        p = tex_dir / f"T_{prefix}_{suffix}_4K.png"
        assert p.exists(), f"Missing icon texture: {p}"
        im = bpy.data.images.load(str(p), check_existing=True)
        im.colorspace_settings.name = colorspace
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = im
        return n

    n_bc = load_img("BaseColor", "sRGB")
    n_orm = load_img("ORM", "Non-Color")
    n_nrm = load_img("NormalGL", "Non-Color")

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(n_orm.outputs["Color"], sep.inputs["Color"])

    # Multiply BaseColor gently with AO for crisp studio icon contrast
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.75
    nt.links.new(n_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(sep.outputs["Red"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 1.15
    nt.links.new(n_nrm.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def setup_studio_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 12
    scene.cycles.samples = 40
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.render.resolution_x = 1152
    scene.render.resolution_y = 1152
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.35

    # Clean procedural 360 studio gradient world so metals & bevels catch rich studio highlights!
    w = bpy.data.worlds.new("IconWorld")
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.85
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.14, 0.17, 0.22, 1.0)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (0.72, 0.78, 0.86, 1.0)
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def add_area_light(name, pos, target, energy, size_x, size_y, color=(1.0, 1.0, 1.0)):
    ld = bpy.data.lights.new(name, type="AREA")
    ld.shape = "RECTANGLE"
    ld.energy = energy
    ld.size = size_x
    ld.size_y = size_y
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    bpy.context.collection.objects.link(lo)
    lo.location = pos
    direction = (target - pos).normalized()
    lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return lo


def render_pistol_icons(group_specs):
    for g in group_specs:
        setup_studio_scene()
        fr = GripFrame(frames_json[g["frame_key"]])
        if g.get("g18_rot"):
            rr = math.radians(-4.2)
            eu = fr.e_up * math.cos(rr) + fr.e_fwd * math.sin(rr)
            ef = -fr.e_up * math.sin(rr) + fr.e_fwd * math.cos(rr)
            fr.e_up = eu / np.linalg.norm(eu)
            fr.e_fwd = ef / np.linalg.norm(ef)

        obj = load_lp_bin_to_blender(g["lp_bin"], g["name"])
        # Crop to ONLY the visible hero side (+s or -s) + optional straps? Actually keeping full 3D object shows realistic thickness & depth!
        # Center object cleanly in world origin aligned with its grip frame!
        ctr = Vector(tuple(fr.origin))
        # Rotate camera in grip-frame at hero 3/4 oblique angle (~22 deg yaw, +14 deg pitch, tilted ~20 deg like real grip icon!)
        side_s = g.get("side_sign", 1.0)
        az = math.radians(g.get("azim_deg", 20.0))
        el = math.radians(g.get("elev_deg", 12.0))
        dist = g.get("dist_mm", 215.0)
        c_dir = (
            fr.e_side * (side_s * math.cos(el) * math.cos(az))
            + fr.e_fwd * (math.cos(el) * math.sin(az))
            + fr.e_up * math.sin(el)
        )
        c_pos = ctr + Vector(tuple(c_dir * dist))
        cam_data = bpy.data.cameras.new("IconCam")
        cam_data.lens = 85.0
        cam_data.clip_start = 1.0
        cam_data.clip_end = 5000.0
        cam = bpy.data.objects.new("IconCam", cam_data)
        bpy.context.collection.objects.link(cam)
        cam.location = c_pos

        # Tilt camera up slightly by ~16 deg so grip panel has dynamic diagonal silhouette inside circular medallion!
        tilt_rad = math.radians(g.get("roll_deg", 14.0))
        up_base = fr.e_up * math.cos(tilt_rad) + fr.e_fwd * math.sin(tilt_rad)
        fwd_cam = (ctr - c_pos).normalized()
        up_ref = Vector(tuple(up_base)).normalized()
        right_cam = fwd_cam.cross(up_ref).normalized()
        true_up = right_cam.cross(fwd_cam).normalized()
        cam.matrix_world = Matrix.Translation(c_pos) @ Matrix((
            (right_cam.x, true_up.x, -fwd_cam.x, 0.0),
            (right_cam.y, true_up.y, -fwd_cam.y, 0.0),
            (right_cam.z, true_up.z, -fwd_cam.z, 0.0),
            (0.0, 0.0, 0.0, 1.0),
        ))
        bpy.context.scene.camera = cam

        # 3-point crisp studio softboxes anchored around camera hemisphere (shows 4K micro-relief & metallic bevels!)
        add_area_light("Key",  c_pos - right_cam * 140 + true_up * 130, ctr, 950000.0, 160.0, 180.0, (1.00, 0.97, 0.93))
        add_area_light("Fill", c_pos + right_cam * 165 - true_up * 45,  ctr, 420000.0, 190.0, 160.0, (0.86, 0.93, 1.00))
        add_area_light("Rim",  ctr - fwd_cam * -120 + right_cam * 90 + true_up * 150, ctr, 680000.0, 90.0, 160.0, (1.00, 0.98, 0.95))

        for stem, tex_dir, prefix in g["patterns"]:
            mat = build_pbr_material(f"Mat_{stem}", tex_dir, prefix)
            obj.data.materials.clear()
            obj.data.materials.append(mat)
            out_png = RAW_DIR / f"{stem}.png"
            bpy.context.scene.render.filepath = str(out_png)
            bpy.ops.render.render(write_still=True)
            print(f"ICON_RAW_OK -> {out_png}", flush=True)


GROUPS = [
    {
        "name": "M1911_Grip",
        "frame_key": "m1911",
        "lp_bin": MODEL_DIR / "m1911/M1911_GripSurface_LowPoly.bin",
        "side_sign": +1.0, "azim_deg": 22.0, "elev_deg": 10.0, "dist_mm": 240.0, "roll_deg": -18.0,
        "patterns": [
            ("ue_m1911_reargrip_pistol_grip_granular", MODEL_DIR / "m1911/Textures/Granular", "M1911_Grip_Granular_V2"),
            ("ue_m1911_reargrip_pistol_grip_diamond",  MODEL_DIR / "m1911/Textures/Diamond",  "M1911_Grip_Diamond_V2"),
            ("ue_m1911_reargrip_pistol_grip_quickdot", MODEL_DIR / "m1911/Textures/QuickDot", "M1911_Grip_QuickDot_V2"),
        ],
    },
    {
        "name": "G18_Grip",
        "frame_key": "g18", "g18_rot": True,
        "lp_bin": MODEL_DIR / "g18/G18_GripSurface_LowPoly.bin",
        "side_sign": -1.0, "azim_deg": -22.0, "elev_deg": 10.0, "dist_mm": 195.0, "roll_deg": 16.0,
        "patterns": [
            ("ue_g18_reargrip_pistol_grip_granular", MODEL_DIR / "g18/Textures/Granular", "G18_Grip_Granular_V2"),
            ("ue_g18_reargrip_pistol_grip_diamond",  MODEL_DIR / "g18/Textures/Diamond",  "G18_Grip_Diamond_V2"),
            ("ue_g18_reargrip_pistol_grip_quickdot", MODEL_DIR / "g18/Textures/QuickDot", "G18_Grip_QuickDot_V2"),
        ],
    },
    {
        "name": "PV2011_GripStd",
        "frame_key": "pv2011",
        "lp_bin": MODEL_DIR / "pv2011/PV2011_GripSurface_LowPoly.bin",
        "side_sign": +1.0, "azim_deg": 24.0, "elev_deg": 11.0, "dist_mm": 195.0, "roll_deg": 16.0,
        "patterns": [
            ("ue_pit_viper2011_reargrip_pistol_grip_granular", MODEL_DIR / "pv2011/Textures/Granular", "PV2011_Grip_Granular_V2"),
            ("ue_pit_viper2011_reargrip_pistol_grip_diamond",  MODEL_DIR / "pv2011/Textures/Diamond",  "PV2011_Grip_Diamond_V2"),
            ("ue_pit_viper2011_reargrip_pistol_grip_quickdot", MODEL_DIR / "pv2011/Textures/QuickDot", "PV2011_Grip_QuickDot_V2"),
        ],
    },
    {
        "name": "PV2011_GripVIP",
        "frame_key": "pv2011_vip",
        "lp_bin": MODEL_DIR / "pv2011/PV2011_VipViperGrip_LowPoly.bin",
        "side_sign": +1.0, "azim_deg": 24.0, "elev_deg": 11.0, "dist_mm": 195.0, "roll_deg": 16.0,
        "patterns": [
            ("ue_pit_viper2011_reargrip_pit_viper_vip_scales", MODEL_DIR / "pv2011/Textures/VipScales", "PV2011_Grip_VipScales_V2"),
        ],
    },
    {
        "name": "RSH12_Grip",
        "frame_key": "rsh12_factory",
        "lp_bin": MODEL_DIR / "rsh12/RSH12_Factory_GripSurface_LowPoly.bin",
        "side_sign": +1.0, "azim_deg": 22.0, "elev_deg": 10.0, "dist_mm": 240.0, "roll_deg": 14.0,
        "patterns": [
            ("ue_rsh12_reargrip_pistol_grip_granular", MODEL_DIR / "rsh12/Textures/Granular", "RSH12_Grip_Granular_V2"),
            ("ue_rsh12_reargrip_pistol_grip_diamond",  MODEL_DIR / "rsh12/Textures/Diamond",  "RSH12_Grip_Diamond_V2"),
            ("ue_rsh12_reargrip_pistol_grip_quickdot", MODEL_DIR / "rsh12/Textures/QuickDot", "RSH12_Grip_QuickDot_V2"),
        ],
    },
]

if __name__ == "__main__":
    render_pistol_icons(GROUPS)
    print("STEP4A_ALL_13_ICONS_RENDERED", flush=True)
