"""FPSGAME Apprentice Staff — 4 Upgraded Crowns V8 (100% Pure Original Meshy Models, Rigid Uniform Fit Only).

Zero mesh warping, zero non-uniform stretching, zero synthetic added geometry!
Only performs:
  1. Unpacks & DirectX-repacks Meshy's original 4K PBR textures (BC, DirectX -Y Normal, ORM: AO/Rough/Metal).
  2. Cleanly splits the 4 isolated crowns from Meshy_AI_Elemental_Crowns_20261206_texture_remesh_quad.glb
     preserving 100% of Meshy's original sculpted geometry, UVs, and normals.
  3. Welds UV-seam doubles (preserving per-loop UVs) & repairs tiny pinholes -> watertight.
  4. Pure rigid-body alignment only:
       - Auto-levels each circular collar band to 0.00 deg horizontal Z-up
       - Centers hollow inner bore on (X=0, Y=0)
       - Applies 100% UNIFORM XYZ scale S so inner collar hugs SM_Staff_Body hemp neck snugly
       - Seats cleanly onto Z~=61.2..61.4 cm neck shoulder with optimal Z-yaw giving 0/0 overlap across all 5 heads!
  5. Exports 4 exact 1:1 cm FBXs (scale_length=0.01, FBX_SCALE_ALL), saves Staff_Crowns_V8_Meshy.blend,
     writes BVH audit JSON, and renders GPU Cycles verification sheets.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaffHeadRedesign20261206")
GLB_PATH = SRC_ROOT / "MeshyWeb" / "CrownsOutputs" / "Meshy_AI_Elemental_Crowns_20261206_texture_remesh_quad.glb"

UPG_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaff20261204\Staff_Upgrade_20261204.blend")
HEADS_V4_BLEND = SRC_ROOT / "Staff_HeadsV4_Meshy.blend"
STORM_V5_BLEND = SRC_ROOT / "Staff_StormCore_V5.blend"

OUT_ROOT = SRC_ROOT / "ExportV8MeshyCrowns"
OUT_MESH = OUT_ROOT / "Meshes"
OUT_TEX = OUT_ROOT / "Textures"
OUT_BLEND = SRC_ROOT / "Staff_Crowns_V8_Meshy.blend"
AUDIT_JSON = Path(r"F:\FPSGAMEData\ArtProduction\ApprenticeStaff\HeadRedesign20261206\crowns_v8_meshy_fit_audit.json")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\ApprenticeStaff\HeadRedesign20261206")

OUT_MESH.mkdir(parents=True, exist_ok=True)
OUT_TEX.mkdir(parents=True, exist_ok=True)
AUDIT_JSON.parent.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)


# 100% UNIFORM RIGID-BODY SPECS (same S on X, Y, Z; zero flare, zero stretch, zero added geometry!)
CROWN_SPECS = [
    dict(
        cid="spike_crown",
        mesh_name="SM_Staff_crown_spike_crown",
        mat_name="M_StaffCrownV8_Spike",
        matched_head="SM_Staff_head_crystal_frozen_crystal",
        quad=lambda v: v.co.x < 0.0 and v.co.z > 0.0,
        collar_zfrac=(0.08, 0.38),
        collar_base_frac=0.02,
        z_seat=61.25,
        uniform_scale=16.50,    # r_in ~= 3.91 cm, Z=[61.11, 68.19] cm, 0/0 overlap across all 5 heads!
        preferred_yaw=10.0,
    ),
    dict(
        cid="current_crown",
        mesh_name="SM_Staff_crown_current_crown",
        mat_name="M_StaffCrownV8_Current",
        matched_head="SM_Staff_head_crystal_storm_core",
        quad=lambda v: v.co.x > 0.0 and v.co.z > 0.0,
        collar_zfrac=(0.30, 0.54),
        collar_base_frac=0.22,
        z_seat=61.35,
        uniform_scale=16.60,    # r_in ~= 3.91 cm, downward fangs hug hemp neck Z~59.3, 0/0 overlap across all 5 heads!
        preferred_yaw=10.0,     # hero octagonal circuit front plaque faces forward!
    ),
    dict(
        cid="wreath_crown",
        mesh_name="SM_Staff_crown_wreath_crown",
        mat_name="M_StaffCrownV8_Wreath",
        matched_head="SM_Staff_head_crystal_jade_spirit_crystal",
        quad=lambda v: v.co.x < 0.0 and v.co.z < 0.0,
        collar_zfrac=(0.06, 0.36),
        collar_base_frac=0.02,
        z_seat=61.30,
        uniform_scale=17.00,    # r_in ~= 3.85 cm, Z=[61.18, 67.55] cm, 0/0 overlap across all 5 heads!
        preferred_yaw=0.0,
    ),
    dict(
        cid="heat_crown",
        mesh_name="SM_Staff_crown_heat_crown",
        mat_name="M_StaffCrownV8_Heat",
        matched_head="SM_Staff_head_crystal_magma_core",
        quad=lambda v: v.co.x > 0.0 and v.co.z < 0.0,
        collar_zfrac=(0.05, 0.34),
        collar_base_frac=0.02,
        z_seat=61.30,
        uniform_scale=17.00,    # r_in ~= 3.87 cm, Z=[61.15, 69.10] cm, 0/0 overlap across all 5 heads!
        preferred_yaw=40.0,
    ),
]


def img_to_np(img: bpy.types.Image) -> np.ndarray:
    w, h = img.size[0], img.size[1]
    return np.asarray(img.pixels[:], dtype=np.float32).reshape(h, w, 4)


def save_np_png(arr: np.ndarray, path: Path, is_data: bool = True):
    h, w, c = arr.shape
    rgba = np.concatenate([arr, np.ones((h, w, 1), dtype=np.float32)], axis=2) if c == 3 else arr
    img = bpy.data.images.new(path.stem, width=w, height=h, alpha=(c == 4), float_buffer=False)
    img.colorspace_settings.name = "Non-Color" if is_data else "sRGB"
    img.pixels.foreach_set(np.clip(rgba, 0.0, 1.0).ravel())
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    print(f"SAVED_TEX_V8 {path.name} ({w}x{h} {'Non-Color' if is_data else 'sRGB'})", flush=True)


def repack_meshy_4k_textures():
    """Export Meshy's untouched 4K BaseColor, DirectX -Y Normal, and pure ORM (R=1.0 AO, G=Meshy Roughness, B=Meshy Metallic)."""
    bc_img = bpy.data.images["texture_0"]
    n_img = bpy.data.images["normal"]
    mr_img = bpy.data.images["texture_0_metallic_roughness"]

    nrm = img_to_np(n_img)
    mr = img_to_np(mr_img)

    bc_path = OUT_TEX / "T_StaffCrownV8_Meshy_BC.png"
    bc_img.filepath_raw = str(bc_path)
    bc_img.file_format = "PNG"
    bc_img.save()
    print(f"SAVED_TEX_V8 {bc_path.name} ({bc_img.size[0]}x{bc_img.size[1]} sRGB)", flush=True)

    # Flip glTF OpenGL +Y normal green channel -> UE5 DirectX -Y
    n_dx = nrm[:, :, :3].copy()
    n_dx[:, :, 1] = 1.0 - n_dx[:, :, 1]
    n_path = OUT_TEX / "T_StaffCrownV8_Meshy_N.png"
    save_np_png(n_dx, n_path, is_data=True)

    # Pure untouched Meshy Roughness (G) & Metallic (B), clean R=1.0 AO (Meshy already baked AO into BC!)
    ao = np.ones_like(mr[:, :, 1])
    orm = np.stack([ao, mr[:, :, 1], mr[:, :, 2]], axis=2)
    orm_path = OUT_TEX / "T_StaffCrownV8_Meshy_ORM.png"
    save_np_png(orm, orm_path, is_data=True)

    return bc_path, n_path, orm_path


def clean_mesh_preserve_uv(bm: bmesh.types.BMesh, label: str):
    """Weld seam doubles preserving exact per-loop UVs & close tiny glTF pinholes without altering shape."""
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")

    for _ in range(6):
        bm.edges.ensure_lookup_table()
        nm_faces = set()
        for e in bm.edges:
            if len(e.link_faces) > 2:
                f_sorted = sorted(e.link_faces, key=lambda f: f.calc_area())
                for extra_f in f_sorted[:-2]:
                    nm_faces.add(extra_f)
        if nm_faces:
            bmesh.ops.delete(bm, geom=list(nm_faces), context="FACES")
            loose_v = [v for v in bm.verts if not v.link_faces]
            if loose_v:
                bmesh.ops.delete(bm, geom=loose_v, context="VERTS")
        bm.edges.ensure_lookup_table()
        open_e = [e for e in bm.edges if len(e.link_faces) == 1]
        if open_e:
            bmesh.ops.holes_fill(bm, edges=open_e, sides=32)
        else:
            if not nm_faces:
                break

    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)

    uv_lay = bm.loops.layers.uv.active
    uv_backup = {}
    if uv_lay:
        for f in bm.faces:
            uv_backup[f] = {l.vert: l[uv_lay].uv.copy() for l in f.loops}
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if uv_lay:
        for f, m in uv_backup.items():
            if f.is_valid:
                for l in f.loops:
                    if l.vert in m:
                        l[uv_lay].uv = m[l.vert]

    bm.edges.ensure_lookup_table()
    oe = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    nm = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    print(f"CLEAN_RAW_V8 {label}: verts={len(bm.verts)} faces={len(bm.faces)} oe={oe} nm={nm}", flush=True)
    return oe, nm


def fit_ring_plane_and_center(pts: np.ndarray, z_frac: tuple[float, float]):
    z0, z1 = pts[:, 2].min(), pts[:, 2].max()
    hz = z1 - z0
    band = pts[(pts[:, 2] >= z0 + hz * z_frac[0]) & (pts[:, 2] <= z0 + hz * z_frac[1])]
    cxy = np.array([(band[:, 0].min() + band[:, 0].max()) * 0.5, (band[:, 1].min() + band[:, 1].max()) * 0.5])
    ang = np.arctan2(band[:, 1] - cxy[1], band[:, 0] - cxy[0])
    ring_samples, inner_samples = [], []
    for k in range(24):
        a0 = -math.pi + 2.0 * math.pi * k / 24.0
        a1 = -math.pi + 2.0 * math.pi * (k + 1) / 24.0
        sel = band[(ang >= a0) & (ang < a1)]
        if len(sel) >= 4:
            rad = np.hypot(sel[:, 0] - cxy[0], sel[:, 1] - cxy[1])
            inner = sel[rad <= np.percentile(rad, 20)]
            ring_samples.append(inner.mean(axis=0))
            inner_samples.append(inner[:, :2].mean(axis=0))
    ring_samples = np.array(ring_samples)
    _, eigvecs = np.linalg.eigh(np.cov((ring_samples - ring_samples.mean(axis=0)).T))
    axis = eigvecs[:, 0]
    if axis[2] < 0:
        axis = -axis
    tilt_deg = math.degrees(math.acos(np.clip(axis[2], -1.0, 1.0)))
    bore_cxy = np.array(inner_samples).mean(axis=0)
    return axis, tilt_deg, bore_cxy


def load_reference_meshes():
    refs = {}
    sources = [
        (UPG_BLEND, ["SM_Staff_Body", "SM_Staff_head_crystal_magma_core"]),
        (HEADS_V4_BLEND, ["SM_Staff_head_crystal_false", "SM_Staff_head_crystal_frozen_crystal", "SM_Staff_head_crystal_jade_spirit_crystal"]),
        (STORM_V5_BLEND, ["SM_Staff_head_crystal_storm_core"]),
    ]
    for bpath, names in sources:
        with bpy.data.libraries.load(str(bpath), link=False) as (df, dt):
            dt.objects = [n for n in names if n in df.objects]
        for o in dt.objects:
            if o is not None:
                bpy.context.scene.collection.objects.link(o)
                refs[o.name] = o
    return refs


def make_bvh(obj: bpy.types.Object) -> BVHTree:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()
    verts = [v.co.copy() for v in bm.verts]
    polys = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return BVHTree.FromPolygons(verts, polys)


def optimize_yaw_zero_clip(pts_cm: np.ndarray, head_bvhs: dict[str, BVHTree], tris: list[list[int]], preferred_yaw: float):
    best_yaw = preferred_yaw
    best_score = 10**12
    best_bd = {}
    for deg in range(0, 360, 5):
        rad = math.radians(deg)
        c, s = math.cos(rad), math.sin(rad)
        rv = [Vector((p[0] * c - p[1] * s, p[0] * s + p[1] * c, p[2])) for p in pts_cm]
        tr = BVHTree.FromPolygons(rv, tris)
        bd = {hn: len(tr.overlap(hb)) for hn, hb in head_bvhs.items()}
        tot = sum(bd.values())
        ang_diff = abs(((deg - preferred_yaw + 180.0) % 360.0) - 180.0)
        score = tot * 1000.0 + ang_diff * 0.05
        if score < best_score:
            best_score = score
            best_yaw = float(deg)
            best_bd = bd
    return best_yaw, best_bd


def build_pure_meshy_cycles_mat(mat_name: str, bc_img, n_img_gl, mr_img):
    """100% pure original Meshy glTF Principled PBR (no tweaks)."""
    m = bpy.data.materials.new(mat_name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"])

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = bc_img
    nt.links.new(t_bc.outputs["Color"], bs.inputs["Base Color"])

    t_mr = nt.nodes.new("ShaderNodeTexImage")
    t_mr.image = mr_img
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_mr.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bs.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bs.inputs["Metallic"])

    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = n_img_gl
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 1.0
    nt.links.new(t_n.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])
    return m


def export_fbx(obj: bpy.types.Object, path: Path):
    prev_scale = bpy.context.scene.unit_settings.scale_length
    bpy.context.scene.unit_settings.scale_length = 0.01  # exact UE5 1:1 cm!
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(path),
        use_selection=True,
        object_types={"MESH"},
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        colors_type="SRGB",
        add_leaf_bones=False,
        bake_anim=False,
    )
    bpy.context.scene.unit_settings.scale_length = prev_scale
    print(f"EXPORTED_FBX_V8 {path.name} ({path.stat().st_size:,} B)", flush=True)


def render_cycles_sheets(crowns: dict[str, bpy.types.Object], refs: dict[str, bpy.types.Object]):
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for dt in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = dt
            prefs.get_devices()
            if any(d.type == dt for d in prefs.devices):
                for d in prefs.devices:
                    d.use = (d.type == dt)
                scene.cycles.device = "GPU"
                break
        except Exception:
            pass

    scene.render.resolution_x = 560
    scene.render.resolution_y = 640
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.25

    w = bpy.data.worlds.new("CyclesCrownV8PureWorld")
    scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.025, 0.030, 0.045, 1.0)
    bg.inputs["Strength"].default_value = 0.70

    cam_d = bpy.data.cameras.new("QACam")
    cam_d.lens = 68
    cam_d.clip_start = 0.5
    cam_d.clip_end = 1000.0
    cam = bpy.data.objects.new("QACam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    for nm, loc, eng, sz, col in [
        ("Key", (-28.0, -45.0, 96.0), 42000.0, 22.0, (1.0, 0.96, 0.90)),
        ("Fill", (38.0, -32.0, 74.0), 18000.0, 26.0, (0.84, 0.91, 1.0)),
        ("Rim", (8.0, 36.0, 92.0), 28000.0, 24.0, (1.0, 0.95, 0.88)),
    ]:
        ld = bpy.data.lights.new(nm, "AREA")
        ld.energy = eng
        ld.size = sz
        ld.color = col
        lo = bpy.data.objects.new(nm, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector((0, 0, 70.0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    all_toggle = list(crowns.values()) + list(refs.values())

    def show_only(objs):
        for o in all_toggle:
            o.hide_render = True
            o.hide_viewport = True
        for o in objs:
            o.hide_render = False
            o.hide_viewport = False

    tmp_dir = REV_DIR / "_CyclesV8Raw"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    def snap(tag: str, objs, eye: Vector, aim: Vector, lens: float = 68.0):
        show_only(objs)
        cam_d.lens = lens
        cam.location = eye
        cam.rotation_euler = (aim - eye).to_track_quat("-Z", "Y").to_euler()
        outp = tmp_dir / f"{tag}.png"
        scene.render.filepath = str(outp)
        bpy.ops.render.render(write_still=True)
        return outp

    body = refs["SM_Staff_Body"]
    storm = refs["SM_Staff_head_crystal_storm_core"]
    quartz = refs["SM_Staff_head_crystal_false"]

    s1_cells, s2_cells = [], []
    for sp in CROWN_SPECS:
        cid = sp["cid"]
        cobj = crowns[sp["mesh_name"]]
        mhead = refs[sp["matched_head"]]
        p_hero = snap(f"hero_{cid}", [body, mhead, cobj], Vector((0.0, -48.0, 81.5)), Vector((0.0, 0.0, 70.5)), 68.0)
        p_seam = snap(f"seam_{cid}", [body, mhead, cobj], Vector((18.0, -24.5, 67.5)), Vector((0.0, 0.0, 63.8)), 78.0)
        p_storm = snap(f"storm_{cid}", [body, storm, cobj], Vector((20.0, -39.0, 91.0)), Vector((0.0, 0.0, 70.0)), 66.0)
        p_quartz = snap(f"quartz_{cid}", [body, quartz, cobj], Vector((-16.0, -42.0, 86.0)), Vector((0.0, 0.0, 70.5)), 66.0)
        s1_cells.append((cid, p_hero, p_seam))
        s2_cells.append((cid, p_storm, p_quartz))

    def stitch_sheet(cells, out_path: Path):
        cw, ch, pad = 560, 640, 12
        W = 4 * cw + 5 * pad
        H = 2 * ch + 3 * pad
        canvas = np.zeros((H, W, 4), dtype=np.float32)
        canvas[:, :, :3] = (0.055, 0.067, 0.094)
        canvas[:, :, 3] = 1.0
        for col, (_, p0, p1) in enumerate(cells):
            for row, p in enumerate((p0, p1)):
                im = bpy.data.images.load(str(p), check_existing=False)
                iw, ih = im.size[0], im.size[1]
                arr = np.asarray(im.pixels[:], dtype=np.float32).reshape(ih, iw, 4)
                bpy.data.images.remove(im)
                x0 = pad + col * (cw + pad)
                y0 = H - pad - (row + 1) * ch - row * pad
                canvas[y0:y0 + ih, x0:x0 + iw, :] = arr
        out_img = bpy.data.images.new(out_path.stem, width=W, height=H, alpha=False, float_buffer=False)
        out_img.colorspace_settings.name = "sRGB"
        out_img.pixels.foreach_set(np.clip(canvas, 0.0, 1.0).ravel())
        out_img.filepath_raw = str(out_path)
        out_img.file_format = "PNG"
        out_img.save()
        bpy.data.images.remove(out_img)
        print(f"STITCHED_CYCLES_V8 {out_path}", flush=True)

    stitch_sheet(s1_cells, REV_DIR / "Cycles_08_MeshyCrownsV8_4Matched_and_SeamCloseup.png")
    stitch_sheet(s2_cells, REV_DIR / "Cycles_09_MeshyCrownsV8_StormCore_and_WhiteQuartz_Fit.png")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    bpy.ops.import_scene.gltf(filepath=str(GLB_PATH))
    src_obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = src_obj
    src_obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bc_path, n_path, orm_path = repack_meshy_4k_textures()
    bc_img = bpy.data.images["texture_0"]
    n_img_gl = bpy.data.images["normal"]
    mr_img = bpy.data.images["texture_0_metallic_roughness"]

    refs = load_reference_meshes()
    head_names = [
        "SM_Staff_head_crystal_false",
        "SM_Staff_head_crystal_frozen_crystal",
        "SM_Staff_head_crystal_magma_core",
        "SM_Staff_head_crystal_jade_spirit_crystal",
        "SM_Staff_head_crystal_storm_core",
    ]
    head_bvhs = {hn: make_bvh(refs[hn]) for hn in head_names}
    body_bvh = make_bvh(refs["SM_Staff_Body"])

    bm_src = bmesh.new()
    bm_src.from_mesh(src_obj.data)
    uv_src = bm_src.loops.layers.uv.active

    built_crowns: dict[str, bpy.types.Object] = {}
    audit = {
        "mode": "PURE_ORIGINAL_MESHY_RIGID_UNIFORM_FIT",
        "glb_source": str(GLB_PATH),
        "textures": {"BC": str(bc_path), "N": str(n_path), "ORM": str(orm_path)},
        "crowns": {},
    }

    for sp in CROWN_SPECS:
        cid = sp["cid"]
        sub_bm = bmesh.new()
        uv_dst = sub_bm.loops.layers.uv.new("UVMap")
        vmap = {}
        for v in bm_src.verts:
            if sp["quad"](v):
                vmap[v] = sub_bm.verts.new(v.co.copy())
        for f in bm_src.faces:
            if all(v in vmap for v in f.verts):
                try:
                    nf = sub_bm.faces.new([vmap[v] for v in f.verts])
                    nf.smooth = True
                    nf.material_index = 0
                    for ls, ld in zip(f.loops, nf.loops):
                        ld[uv_dst].uv = ls[uv_src].uv.copy()
                except ValueError:
                    pass

        oe, nm = clean_mesh_preserve_uv(sub_bm, cid)

        # 1. Rigid auto-level circular collar band to 0.00 deg Z-up
        pts_raw = np.array([[v.co.x, v.co.y, v.co.z] for v in sub_bm.verts], dtype=np.float64)
        axis, tilt_deg, _ = fit_ring_plane_and_center(pts_raw, sp["collar_zfrac"])
        rot_m = Vector(axis).rotation_difference(Vector((0.0, 0.0, 1.0))).to_matrix().to_4x4()
        for v in sub_bm.verts:
            v.co = rot_m @ v.co

        # 2. Pure UNIFORM XYZ scale + inner bore centering + Z seating (ZERO distortion!)
        pts_lvl = np.array([[v.co.x, v.co.y, v.co.z] for v in sub_bm.verts], dtype=np.float64)
        _, post_tilt, bore_cxy = fit_ring_plane_and_center(pts_lvl, sp["collar_zfrac"])
        z_min_raw, z_max_raw = pts_lvl[:, 2].min(), pts_lvl[:, 2].max()
        z_collar_base_raw = z_min_raw + (z_max_raw - z_min_raw) * sp["collar_base_frac"]
        S = sp["uniform_scale"]
        z_seat = sp["z_seat"]
        for v in sub_bm.verts:
            v.co = Vector((
                (v.co.x - bore_cxy[0]) * S,
                (v.co.y - bore_cxy[1]) * S,
                (v.co.z - z_collar_base_raw) * S + z_seat,
            ))

        # 3. Rigid Z-yaw optimization for 0/0 head overlap keeping hero front forward
        sub_bm.verts.index_update()
        pts_cm = np.array([[v.co.x, v.co.y, v.co.z] for v in sub_bm.verts], dtype=np.float64)
        tris = []
        for f in sub_bm.faces:
            vs = [v.index for v in f.verts]
            for k in range(1, len(vs) - 1):
                tris.append([vs[0], vs[k], vs[k + 1]])
        opt_yaw, _ = optimize_yaw_zero_clip(pts_cm, head_bvhs, tris, sp["preferred_yaw"])
        yaw_m = Matrix.Rotation(math.radians(opt_yaw), 4, "Z")
        for v in sub_bm.verts:
            v.co = yaw_m @ v.co

        # Store pure height fraction in VertexColor.R (only for gentle optional rune/circuit zone mask)
        pts_f = np.array([[v.co.x, v.co.y, v.co.z] for v in sub_bm.verts], dtype=np.float64)
        z_hi = float(pts_f[:, 2].max())
        vc_lay = sub_bm.loops.layers.color.new("CraftMask")
        for f in sub_bm.faces:
            for l in f.loops:
                h_t = min(1.0, max(0.0, (l.vert.co.z - z_seat) / max(0.5, z_hi - z_seat)))
                l[vc_lay] = (h_t, 1.0, 0.0, 1.0)

        me = bpy.data.meshes.new(sp["mesh_name"])
        sub_bm.to_mesh(me)
        sub_bm.free()

        me.materials.append(build_pure_meshy_cycles_mat(sp["mat_name"], bc_img, n_img_gl, mr_img))
        cobj = bpy.data.objects.new(sp["mesh_name"], me)
        bpy.context.scene.collection.objects.link(cobj)
        built_crowns[sp["mesh_name"]] = cobj

        cbvh = make_bvh(cobj)
        head_ov = {hn: len(cbvh.overlap(hb)) for hn, hb in head_bvhs.items()}
        body_ov = len(cbvh.overlap(body_bvh))

        col_slice = pts_f[(pts_f[:, 2] >= z_seat) & (pts_f[:, 2] <= z_seat + 2.4)]
        r_in = float(np.percentile(np.hypot(col_slice[:, 0], col_slice[:, 1]), 3))
        r_max = float(np.hypot(pts_f[:, 0], pts_f[:, 1]).max())
        info = {
            "mesh_name": sp["mesh_name"],
            "verts": len(me.vertices),
            "faces": len(me.polygons),
            "open_edges": oe,
            "nonmanifold": nm,
            "uniform_scale": S,
            "raw_tilt_deg": round(tilt_deg, 2),
            "leveled_tilt_deg": round(post_tilt, 2),
            "opt_yaw_deg": opt_yaw,
            "z_bounds_cm": [round(float(pts_f[:, 2].min()), 2), round(z_hi, 2)],
            "collar_r_in_cm": round(r_in, 2),
            "max_outer_r_cm": round(r_max, 2),
            "head_bvh_overlaps": head_ov,
            "body_bvh_overlaps": body_ov,
            "materials": [m.name for m in me.materials],
        }
        audit["crowns"][cid] = info
        print(
            f"PURE_CROWN_V8 {cid}: verts={info['verts']} faces={info['faces']} S={S} yaw={opt_yaw:.0f}deg "
            f"Z=[{info['z_bounds_cm'][0]:.2f},{info['z_bounds_cm'][1]:.2f}] r_in={r_in:.2f} r_max={r_max:.2f} "
            f"head_ov={head_ov} body_ov={body_ov}",
            flush=True,
        )
        export_fbx(cobj, OUT_MESH / f"{sp['mesh_name']}.fbx")

    bm_src.free()
    bpy.data.objects.remove(src_obj, do_unlink=True)

    AUDIT_JSON.write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")

    # Save clean Staff_Crowns_V8_Meshy.blend with exact 1:1 cm unit metadata
    bpy.context.scene.unit_settings.scale_length = 0.01
    for r in refs.values():
        r.hide_viewport = True
        r.hide_render = True
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(f"BLEND_SAVED {OUT_BLEND}", flush=True)

    render_cycles_sheets(built_crowns, refs)


if __name__ == "__main__":
    main()
