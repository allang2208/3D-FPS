r"""SSS-26M (`sniper_skeleton_stock` Model R1) — Step 3 (Blender 5.1):
1. Conforms canonical `SSS-26M` LowPoly (`low.npz` + `mikk.npz` + `uv.npy`) to ALL 4 production UE-cm `.bin` assets:
     - SM_M24_ReceiverStock_Advanced.bin  (2 slots: untouched UGR-2 receiver slot[0] trimmed at Y=-16 mm + SSS-26M slot[1])
     - SM_M24_ReceiverStock_Native.bin    (2 slots: untouched native receiver slot[0] trimmed at Y=-16 mm + SSS-26M slot[1])
     - SM_SniperSkeleton_SVCH.bin         (1 slot:  SSS-26M + 14 mm curved collar at X=-5.00, Y0=+47.0, Z=+87.5 mm, scale=0.648)
     - SM_SniperSkeleton_SVD.bin          (1 slot:  SSS-26M + 16 mm curved shroud at X=+0.04, Y0=+129.0, Z=+51.8 mm, scale=0.854)
   - Zero `recalc_face_normals` on open M24 `slot[0]` shells (100% preserved outward custom normals & winding!).
   - Hard assertions on zero NaN/Inf, positive signed volume on SSS-26M, exact LOP planes, exact slot counts!
2. Renders a Cycles GPU **Baked 4K PBR LowPoly Pre-Import Proof Sheet** (front 3/4, rear 3/4, diamond-knurl/laser macro,
   buttpad/cant-scale macro) AND the **Crisp Raw Side-Profile Transparent Icon** (`stock_sniper_skeleton_stock_raw.png`)
   using the ACTUAL baked LowPoly + ACTUAL 4K `T_SSS26M_{BaseColor,ORM,NormalGL}_4K.png` textures!
"""
import json, math, sys, time
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler

sys.dont_write_bytecode = True
BAL_TOOLS   = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\BalancedRearGripV2_20261226")
RIFLE_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\RearGripUGR2_Rifles")
for p in (str(BAL_TOOLS), str(RIFLE_TOOLS)):
    if p not in sys.path:
        sys.path.insert(0, p)

from build_balanced_concept_r1 import setup_studio_gpu
from step2_build_all18_rifles_blender import load_source_grip_fbx

t0 = time.time()
WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\SniperSkeletonStockV2_20261226\Model_R1")
EXP_DIR   = Path(r"D:\FPS3D\FPSGAME\Work\SniperSkeletonStockV2_20261226\LiveExport")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperSkeletonStockV2_20261226\Model_R1")
TEX_ROOT  = PROD_ROOT / "Textures"
MESH_ROOT = PROD_ROOT / "Meshes"
ICON_RAW  = PROD_ROOT / "IconsRaw"
REV_ROOT  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\SniperSkeletonStockV2_20261226\Model_R1")
for d in (MESH_ROOT, ICON_RAW, REV_ROOT, WORK_ROOT / "PreImportRenders"):
    d.mkdir(parents=True, exist_ok=True)

HW_MAIN = 15.8


def smootherstep_np(e0, e1, x):
    t = np.clip((x - e0) / max(1e-8, e1 - e0), 0.0, 1.0)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def conform_sss26m_variant(L, B, UV, bridge_spec, mat4_bl_mm):
    """Conforms canonical `SSS_00_CurvedBridge` (`i == 0`) analytically to target rifle receiver section,
    recomputes crisp smooth normals ONLY on the deformed bridge, preserves exact MikkTSpace normals on parts 1..18,
    then transforms the entire stock into target weapon Blender-mm frame and converts to UE-cm arrays!"""
    p = L["p"].astype(np.float64).copy()      # (V, 3) Blender mm
    f = L["f"].astype(np.int32).copy()        # (T, 3)
    n = B["n"].astype(np.float64).copy()      # (T, 3, 3) MikkTSpace normals
    uv0 = UV.astype(np.float32).copy()        # (T, 3, 2)
    oi = L["i"].astype(np.int32)

    # Identify vertices belonging exclusively to SSS_00_CurvedBridge (oi == 0)
    br_faces = np.flatnonzero(oi == 0)
    br_verts = np.unique(f[br_faces].ravel())

    if bridge_spec is not None and len(br_verts) > 0:
        pb = p[br_verts]
        # Canonical bridge ran Y = +18.0 -> -14.0 mm, hw = 17.8 -> 15.8, zb = -21.0 -> -33.0, zt = 0.0
        u = np.clip((18.0 - pb[:, 1]) / 32.0, 0.0, 1.0)
        w = smootherstep_np(0.0, 1.0, u)
        hw_can = 17.8 * (1.0 - w) + HW_MAIN * w
        zb_can = -21.0 * (1.0 - w) + (-33.0) * w
        zc_can = 0.5 * zb_can
        hh_can = np.maximum(0.5, -0.5 * zb_can)

        nx = pb[:, 0] / np.maximum(0.5, hw_can)
        nz = (pb[:, 2] - zc_can) / hh_can

        y_recv  = float(bridge_spec["y_recv"])
        y_end   = float(bridge_spec.get("y_end", -14.0))
        hw_recv = float(bridge_spec["hw_recv"])
        zb_recv = float(bridge_spec["zb_recv"])
        zt_recv = float(bridge_spec.get("zt_recv", 0.0))

        yy_new = y_recv * (1.0 - u) + y_end * u
        hw_new = hw_recv * (1.0 - w) + HW_MAIN * w
        zb_new = zb_recv * (1.0 - w) + (-33.0) * w
        zt_new = zt_recv * (1.0 - w) + 0.0 * w
        zc_new = 0.5 * (zt_new + zb_new)
        hh_new = 0.5 * (zt_new - zb_new)

        p[br_verts, 0] = nx * hw_new
        p[br_verts, 1] = yy_new
        p[br_verts, 2] = zc_new + nz * hh_new

        # Recompute crisp 42-deg area-weighted normals ONLY for deformed bridge faces (oi == 0)
        v0 = p[f[br_faces, 0]]; v1 = p[f[br_faces, 1]]; v2 = p[f[br_faces, 2]]
        fn = np.cross(v1 - v0, v2 - v0)
        fn_u = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
        cos_th = math.cos(math.radians(42.0))
        v_to_bf = {}
        for k_loc, fi_g in enumerate(br_faces):
            for vi in f[fi_g]:
                v_to_bf.setdefault(int(vi), []).append(k_loc)
        for k_loc, fi_g in enumerate(br_faces):
            nf0 = fn_u[k_loc]
            for ci in range(3):
                vi = int(f[fi_g, ci])
                acc = np.zeros(3, dtype=np.float64)
                for kj in v_to_bf[vi]:
                    if float(np.dot(nf0, fn_u[kj])) >= cos_th:
                        acc += fn[kj]
                ln = np.linalg.norm(acc)
                n[fi_g, ci] = (acc / ln) if ln > 1e-12 else nf0

    # Verify positive signed volume of closed SSS-26M assembly before world transform!
    v0 = p[f[:, 0]]; v1 = p[f[:, 1]]; v2 = p[f[:, 2]]
    svol = float(np.sum(np.einsum("ij,ij->i", v0, np.cross(v1, v2))) / 6.0)
    assert svol > 50000.0, f"Unexpected SSS-26M signed volume: {svol:.1f} mm^3!"

    # Apply target weapon rigid + uniform-scale transform `mat4_bl_mm` (4x4 numpy matrix in mm)
    R3 = mat4_bl_mm[:3, :3]
    t3 = mat4_bl_mm[:3, 3]
    p_w = p @ R3.T + t3[None, :]
    # Pure positive uniform scale + rotation -> normal transform is simply normalized R3
    n_w = np.einsum("tci,ji->tcj", n, R3)
    n_w /= np.maximum(np.linalg.norm(n_w, axis=2, keepdims=True), 1e-8)

    # Convert Blender mm -> UE cm (`[+0.1, -0.1, +0.1]`, normal `[+1, -1, +1]`, UV `(u, 1-v)`)
    co_ue = (p_w * np.array([0.1, -0.1, 0.1])).astype(np.float32)
    n_ue  = (n_w * np.array([1.0, -1.0, 1.0])).astype(np.float32)
    n_ue /= np.maximum(np.linalg.norm(n_ue, axis=2, keepdims=True), 1e-8)
    uv_ue = uv0.copy()
    uv_ue[:, :, 1] = 1.0 - uv_ue[:, :, 1]
    return co_ue, f, n_ue, uv_ue


def extract_m24_receiver_slot0_ue(fbx_path: Path, trim_y_mm: float = -16.0):
    """Load live M24 stock FBX, preserve 100.0% of slot[0]'s outward custom normals & UVs (ZERO recalc_face_normals!),
    delete slot[1] & old rear neck `Y < trim_y_mm`, and return clean UE-cm arrays!"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = load_source_grip_fbx(str(fbx_path), "M24_RecvSrc")
    me = ob.data
    me.calc_loop_triangles()

    # Capture exact original custom corner normals & UVs before trimming!
    orig_cn = [Vector(cn.vector).normalized() for cn in me.corner_normals]
    bm = bmesh.new(); bm.from_mesh(me)
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    lnx = bm.loops.layers.float.new("cnx")
    lny = bm.loops.layers.float.new("cny")
    lnz = bm.loops.layers.float.new("cnz")
    li = 0
    for f in bm.faces:
        for lp in f.loops:
            nv = orig_cn[li]
            lp[lnx], lp[lny], lp[lnz] = nv.x, nv.y, nv.z
            li += 1

    # Delete slot != 0 and any face strictly behind trim plane (`trim_y_mm + 0.5 mm`)
    trim_m = trim_y_mm * 0.001
    del_f = [f for f in bm.faces if f.material_index != 0 or all(v.co.y < (trim_m + 0.0005) for v in f.verts)]
    bmesh.ops.delete(bm, geom=del_f, context="FACES")

    # Clamp overhanging boundary vertices cleanly onto `Y = trim_m` (buried safely inside curved bridge!)
    for v in bm.verts:
        if v.co.y < trim_m:
            v.co.y = trim_m

    # Triangulate cleanly (preserving per-loop custom normals & UVs!)
    bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    uv_layer = bm.loops.layers.uv.active

    # Convert Blender meters -> UE cm (`[+100, -100, +100]`, normal `[+1, -1, +1]`, UV `(u, 1-v)`)
    co_ue = np.array([[v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0] for v in bm.verts], dtype=np.float32)
    tris, n_ue, uv_ue = [], [], []
    for f in bm.faces:
        if len(f.verts) != 3:
            continue
        tris.append([v.index for v in f.verts])
        fn3, fuv3 = [], []
        for lp in f.loops:
            nv = np.array([lp[lnx], -lp[lny], lp[lnz]], dtype=np.float64)
            nl = np.linalg.norm(nv)
            fn3.append((nv / nl) if nl > 1e-8 else np.array([0.0, 0.0, 1.0]))
            if uv_layer is not None:
                u0, v0 = lp[uv_layer].uv
                fuv3.append([float(u0), 1.0 - float(v0)])
            else:
                fuv3.append([0.0, 0.0])
        n_ue.append(fn3); uv_ue.append(fuv3)
    bm.free()
    return (
        co_ue,
        np.array(tris, dtype=np.int32),
        np.array(n_ue, dtype=np.float32),
        np.array(uv_ue, dtype=np.float32),
    )


def write_ue_bin(name: str, slots: list, parts: list, out_paths: list):
    """Write GeometryScript-ready UE-cm `.bin` from one or more `(co_ue, tris, n_ue, uv_ue, mat_id)` tuples."""
    all_co, all_tri, all_n, all_uv, all_m = [], [], [], [], []
    v_off = 0
    for co, tri, nrm, uv, mid in parts:
        assert np.isfinite(co).all() and np.isfinite(nrm).all() and np.isfinite(uv).all(), f"NaN/Inf in {name}!"
        # Remove any exact-duplicate identical triangles within each part
        _, inv, counts = np.unique(np.sort(tri, axis=1), axis=0, return_inverse=True, return_counts=True)
        keep = (counts[inv] == 1)
        tri = tri[keep]; nrm = nrm[keep]; uv = uv[keep]
        all_co.append(co.astype(np.float32))
        all_tri.append((tri + v_off).astype(np.int32))
        all_n.append(nrm.astype(np.float32))
        all_uv.append(uv.astype(np.float32))
        all_m.append(np.full(len(tri), int(mid), dtype=np.int32))
        v_off += len(co)

    co_cat  = np.concatenate(all_co,  axis=0)
    tri_cat = np.concatenate(all_tri, axis=0)
    n_cat   = np.concatenate(all_n,   axis=0)
    uv_cat  = np.concatenate(all_uv,  axis=0)
    m_cat   = np.concatenate(all_m,   axis=0)

    head = {
        "name": name,
        "file": f"{name}.bin",
        "slots": slots,
        "vertices": int(len(co_cat)),
        "triangles": int(len(tri_cat)),
        "uv_sets": 2,
        "bbox_min_cm": [round(float(x), 3) for x in co_cat.min(axis=0)],
        "bbox_max_cm": [round(float(x), 3) for x in co_cat.max(axis=0)],
    }
    for bp in out_paths:
        bp.parent.mkdir(parents=True, exist_ok=True)
        with bp.open("wb") as fp:
            fp.write((json.dumps(head) + "\n").encode("utf-8"))
            co_cat.tofile(fp); tri_cat.tofile(fp); n_cat.tofile(fp)
            uv_cat.tofile(fp); uv_cat.tofile(fp); m_cat.tofile(fp)
    print(f"WROTE_BIN {name:30s} slots={slots} verts={head['vertices']:6,} tris={head['triangles']:6,} bbox={head['bbox_min_cm']}..{head['bbox_max_cm']}", flush=True)
    return head


def make_transform_mm(tx, ty, tz, scale, rot_z_deg=0.0):
    th = math.radians(rot_z_deg)
    c, s = math.cos(th), math.sin(th)
    M = np.eye(4, dtype=np.float64)
    M[0, 0] =  c * scale; M[0, 1] = -s * scale
    M[1, 0] =  s * scale; M[1, 1] =  c * scale
    M[2, 2] =  scale
    M[0, 3] = tx; M[1, 3] = ty; M[2, 3] = tz
    return M


def render_baked_lowpoly_proof_and_icon(L, B, UV):
    """Build Cycles scene of ACTUAL baked LowPoly with ACTUAL 4K `T_SSS26M_{BaseColor,ORM,NormalGL}_4K.png`,
    render 4 pre-import PBR verification shots + crisp 1600x1200 transparent RGBA raw icon!"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = setup_studio_gpu(bg_color=(0.055, 0.064, 0.078), bg_strength=0.38, samples=44, exposure=+0.12, light_scale=0.0)
    col = bpy.context.scene.collection

    # Clear any default lights & add crisp gunsmith product lighting
    for lo in [o for o in list(bpy.data.objects) if o.type == "LIGHT"]:
        bpy.data.objects.remove(lo, do_unlink=True)
    for name, loc, tgt, energy, sz, color in [
        ("KeyL", (-0.82,  0.28,  0.54), (0.0, -0.135, -0.03), 68.0, 0.46, (1.00, 0.96, 0.91)),
        ("FillL",(-0.96, -0.52, -0.18), (0.0, -0.135, -0.04), 22.0, 0.92, (0.80, 0.90, 1.00)),
        ("KeyR", ( 0.82,  0.28,  0.54), (0.0, -0.135, -0.03), 68.0, 0.46, (1.00, 0.96, 0.91)),
        ("FillR",( 0.96, -0.52, -0.18), (0.0, -0.135, -0.04), 22.0, 0.92, (0.80, 0.90, 1.00)),
        ("TopR", ( 0.00, -0.06,  0.90), (0.0, -0.135,  0.00), 56.0, 0.56, (0.96, 0.98, 1.00)),
        ("LowR", ( 0.00, -0.18, -0.80), (0.0, -0.135, -0.05), 18.0, 0.72, (0.86, 0.92, 1.00)),
    ]:
        ld = bpy.data.lights.new(name, "AREA"); ld.energy = energy; ld.size = sz; ld.color = color
        lo = bpy.data.objects.new(name, ld); col.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    # Construct Blender mesh from exact `low.npz` (meters = mm * 0.001) + exact `mikk.npz` normals + `uv.npy`!
    p_m = L["p"].astype(np.float64) * 0.001
    f_i = L["f"].astype(np.int32)
    me = bpy.data.meshes.new("SSS26M_BakedLowPoly")
    me.from_pydata(p_m.tolist(), [], f_i.tolist())
    uvl = me.uv_layers.new(name="UVMap")
    uv_flat = UV.reshape(-1, 2)
    uvl.data.foreach_set("uv", uv_flat.ravel())
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.normals_split_custom_set(B["n"].reshape(-1, 3).tolist())
    me.update()

    # Bind REAL baked 4K PBR maps (`BaseColor`, `ORM`, `NormalGL`)!
    mat = bpy.data.materials.new("MI_SSS26M_Baked4K")
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = bpy.data.images.load(str(TEX_ROOT / "T_SSS26M_BaseColor_4K.png"))
    t_bc.image.colorspace_settings.name = "sRGB"

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = bpy.data.images.load(str(TEX_ROOT / "T_SSS26M_ORM_4K.png"))
    t_orm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])

    mul_ao = nt.nodes.new("ShaderNodeMix"); mul_ao.data_type = "RGBA"; mul_ao.blend_type = "MULTIPLY"
    mul_ao.inputs["Factor"].default_value = 0.72
    nt.links.new(t_bc.outputs["Color"], mul_ao.inputs["A"])
    nt.links.new(sep.outputs["Red"],    mul_ao.inputs["B"])
    nt.links.new(mul_ao.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"],  bsdf.inputs["Metallic"])

    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = bpy.data.images.load(str(TEX_ROOT / "T_SSS26M_NormalGL_4K.png"))
    t_n.image.colorspace_settings.name = "Non-Color"
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.0
    nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    me.materials.append(mat)
    ob = bpy.data.objects.new("SSS26M_BakedLowPoly", me)
    col.objects.link(ob)

    def shoot(loc_mm, tgt_mm, lens, rx, ry, out_p, transparent=False):
        cd = bpy.data.cameras.new("C"); cd.lens = lens; cd.clip_start = 0.005
        cm = bpy.data.objects.new("C", cd); col.objects.link(cm)
        cm.location = Vector((loc_mm[0]*0.001, loc_mm[1]*0.001, loc_mm[2]*0.001))
        cm.rotation_euler = (Vector((tgt_mm[0]*0.001, tgt_mm[1]*0.001, tgt_mm[2]*0.001)) - cm.location).to_track_quat("-Z", "Y").to_euler()
        scene.camera = cm
        scene.render.film_transparent = transparent
        scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
        scene.render.resolution_x = rx; scene.render.resolution_y = ry
        scene.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(cm, do_unlink=True); bpy.data.cameras.remove(cd)

    rdir = WORK_ROOT / "PreImportRenders"
    shoot((-430,  105,  70), (0, -132, -36), 62.0, 960, 640, rdir / "P01_Baked4K_Front34.png")
    shoot(( 430, -380,  80), (0, -142, -36), 62.0, 960, 640, rdir / "P02_Baked4K_Rear34.png")
    shoot((-200,  -82,  46), (0, -162,  +2), 68.0, 960, 640, rdir / "P03_Baked4K_MacroCheekKnurl.png")
    shoot((-225, -275, -42), (0, -206, -54), 68.0, 960, 640, rdir / "P04_Baked4K_MacroLOPButtpad.png")

    # Crisp transparent RGBA raw icon matching `stock_sniper_skeleton_stock.png` (side profile, front on left, buttpad on right, slight 3° depth!)
    scene.cycles.samples = 64
    scene.view_settings.exposure = +0.28
    shoot((-640, -108, -28), (0, -132, -38), 80.0, 1600, 1200, ICON_RAW / "stock_sniper_skeleton_stock_raw.png", transparent=True)
    print("PREIMPORT_BAKED4K_AND_ICON_RAW_DONE", flush=True)


def main():
    L  = dict(np.load(WORK_ROOT / "low.npz"))
    B  = dict(np.load(WORK_ROOT / "mikk.npz"))
    UV = np.load(WORK_ROOT / "uv.npy")

    registry = {}

    # 1) M24 ADVANCED (`SM_M24_ReceiverStock_Advanced`: slot[0]=UGR-2 recv trimmed Y=-16, slot[1]=SSS-26M)
    m24_scale = 1.215; m24_y0 = -33.5
    M_m24 = make_transform_mm(0.0, m24_y0, 107.0, m24_scale, rot_z_deg=0.0)
    adv_s0 = extract_m24_receiver_slot0_ue(EXP_DIR / "m24_skel_adv.fbx", trim_y_mm=-16.0)
    adv_s1 = conform_sss26m_variant(L, B, UV, {
        "y_recv": (+20.5 / m24_scale), "y_end": -14.0,
        "hw_recv": 22.30 / m24_scale, "zb_recv": (86.1 - 107.0) / m24_scale, "zt_recv": 0.0,
    }, M_m24)
    registry["SM_M24_ReceiverStock_Advanced"] = write_ue_bin(
        "SM_M24_ReceiverStock_Advanced",
        ["M24_NewReceiverMetal", "MI_SSS26M_Weathered"],
        [(*adv_s0, 0), (*adv_s1, 1)],
        [WORK_ROOT / "SM_M24_ReceiverStock_Advanced.bin", MESH_ROOT / "SM_M24_ReceiverStock_Advanced.bin"],
    )

    # 2) M24 NATIVE (`SM_M24_ReceiverStock_Native`: slot[0]=Native recv trimmed Y=-16, slot[1]=SSS-26M)
    nat_s0 = extract_m24_receiver_slot0_ue(EXP_DIR / "m24_skel_nat.fbx", trim_y_mm=-16.0)
    nat_s1 = conform_sss26m_variant(L, B, UV, {
        "y_recv": (+20.5 / m24_scale), "y_end": -14.0,
        "hw_recv": 22.45 / m24_scale, "zb_recv": (83.4 - 107.0) / m24_scale, "zt_recv": 0.0,
    }, M_m24)
    registry["SM_M24_ReceiverStock_Native"] = write_ue_bin(
        "SM_M24_ReceiverStock_Native",
        ["M24_NewReceiverMetal", "MI_SSS26M_Weathered"],
        [(*nat_s0, 0), (*nat_s1, 1)],
        [WORK_ROOT / "SM_M24_ReceiverStock_Native.bin", MESH_ROOT / "SM_M24_ReceiverStock_Native.bin"],
    )

    # 3) SVCh (`SM_SniperSkeleton_SVCH`: single slot[0]=MI_SSS26M_Weathered, raised +14 mm dead-flush with upper roof!)
    svch_scale = 0.648
    M_svch = make_transform_mm(-5.0, 47.0, 87.5, svch_scale, rot_z_deg=180.0)
    svch_s0 = conform_sss26m_variant(L, B, UV, {
        "y_recv": (+16.0 / svch_scale), "y_end": -14.0,
        "hw_recv": 14.8 / svch_scale, "zb_recv": -32.0 / svch_scale, "zt_recv": 0.0,
    }, M_svch)
    registry["SM_SniperSkeleton_SVCH"] = write_ue_bin(
        "SM_SniperSkeleton_SVCH",
        ["MI_SSS26M_Weathered"],
        [(*svch_s0, 0)],
        [WORK_ROOT / "SM_SniperSkeleton_SVCH.bin", MESH_ROOT / "SM_SniperSkeleton_SVCH.bin"],
    )

    # 4) SVD (`SM_SniperSkeleton_SVD`: single slot[0]=MI_SSS26M_Weathered, zero 40 mm tube, 16 mm shroud on trunnion!)
    svd_scale = 0.854
    M_svd = make_transform_mm(0.04, 129.0, 51.8, svd_scale, rot_z_deg=180.0)
    svd_s0 = conform_sss26m_variant(L, B, UV, {
        "y_recv": (+23.0 / svd_scale), "y_end": -14.0,
        "hw_recv": 14.8 / svd_scale, "zb_recv": -36.5 / svd_scale, "zt_recv": 0.0,
    }, M_svd)
    registry["SM_SniperSkeleton_SVD"] = write_ue_bin(
        "SM_SniperSkeleton_SVD",
        ["MI_SSS26M_Weathered"],
        [(*svd_s0, 0)],
        [WORK_ROOT / "SM_SniperSkeleton_SVD.bin", MESH_ROOT / "SM_SniperSkeleton_SVD.bin"],
    )

    # Hard LOP plane sanity assertions (UE cm, where Y_ue = -Y_bl!)
    # M24 buttpad was Y_bl = -361.6 mm -> Y_ue = +36.16 cm
    assert abs(registry["SM_M24_ReceiverStock_Advanced"]["bbox_max_cm"][1] - 36.16) < 0.20
    assert abs(registry["SM_M24_ReceiverStock_Native"]["bbox_max_cm"][1]   - 36.16) < 0.20
    # SVCh buttpad was Y_bl = +222.0 mm -> Y_ue = -22.20 cm
    assert abs(registry["SM_SniperSkeleton_SVCH"]["bbox_min_cm"][1]        - (-22.20)) < 0.25
    # SVD buttpad was Y_bl = +359.5 mm -> Y_ue = -35.95 cm
    assert abs(registry["SM_SniperSkeleton_SVD"]["bbox_min_cm"][1]         - (-35.95)) < 0.25

    (WORK_ROOT / "bins_registry.json").write_text(json.dumps(registry, indent=2), encoding="utf-8")
    (PROD_ROOT / "bins_registry.json").write_text(json.dumps(registry, indent=2), encoding="utf-8")

    # Render Baked 4K LowPoly Proof + Transparent Raw Icon!
    render_baked_lowpoly_proof_and_icon(L, B, UV)
    print(f"STEP3_ALL_4_BINS_AND_BAKED_PROOF_DONE ({time.time()-t0:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
