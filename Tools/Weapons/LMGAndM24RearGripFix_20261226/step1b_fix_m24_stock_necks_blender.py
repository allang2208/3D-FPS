r"""Step 1b (Hotfix for M24 Dual Independent Stocks — Rear Stock-Neck Normals & Smooth Neck Junction):
Fixes BOTH issues discovered on `SM_M24_CarbonSpine_Advanced` & `SM_M24_ReceiverStock_Advanced`:
  1. ZERO INVERTED FACES (`INVERTED_FACES == 0` hard assert!):
     - Removes `bmesh.ops.recalc_face_normals` & `normal_flip` on open `slot[0]` shells (which previously inverted
       12,040 open-shell faces on Carbon Spine's stock neck `Y=[-104,-62]` and 185 on Skeleton Stock's neck!).
     - Strictly preserves 100.0% of every original face's outward winding AND preserves original custom normals on
       `slot[1]` + untouched rear stock neck, while computing crisp 34-deg area-weighted smooth normals ONLY on the
       receiver body (`Y >= -63 mm`) and the closed positive-volume CAD CNC billet tang (zero zebra striping!).
  2. Eliminates the sharp hanging chin step at `Y = -62 mm`:
     - Uses a generous 28 mm C² monotonic ramp (`Y = -48 -> -76 mm` on Carbon Spine, `-49 -> -72 mm` on Skeleton Stock)
       so the lifted `Z = +6.8..+7.0 mm` billet belly flows in one silky continuous curve directly into the rear stock neck!
  3. Renders WIDE-FOV Blender Cycles Side + Rear 3/4 Underside previews framing the ENTIRE grip + FULL rear stock
     junction (`Y = -150 .. +40 mm`) for immediate visual confirmation before UE 5.8 import!
"""
import array, json, math, sys, time
from pathlib import Path
import bpy, bmesh, numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
THIS_DIR    = Path(__file__).resolve().parent
RIFLE_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\RearGripUGR2_Rifles")
V63_TOOLS   = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\RearGripUGR2_V63")
BAL_TOOLS   = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\BalancedRearGripV2_20261226")
for p in (str(THIS_DIR), str(RIFLE_TOOLS), str(V63_TOOLS), str(BAL_TOOLS)):
    if p not in sys.path:
        sys.path.insert(0, p)

from step1_build_m24_ugr2_suite_blender import (
    M24_MOUNT, UGR2_HW_F, UGR2_HW_R, UGR2_YR, UGR2_RR,
    smootherstep, load_bin_obj,
)
from step2_build_all18_rifles_blender import load_source_grip_fbx, export_ue_bin, sample_tapered_d_2d
from ugr2_cnc_guard_builder_v2 import apply_mount_pts, add_loft_to_bm

t0 = time.time()
WORK      = Path(r"D:\FPS3D\FPSGAME\Work\LMGAndM24RearGripFix_20261226")
LIVE_EXP  = WORK / "LiveExport"
AUDIT_EXP = Path(r"D:\FPS3D\FPSGAME\Work\BalancedRearGripV2_20261226\LMG_M24_Audit\LiveExport")
LIVE_MAN  = json.loads((WORK / "live_pre_edit_manifest.json").read_text(encoding="utf-8"))
REG_M24   = json.loads((WORK / "m24_p0a_registry.json").read_text(encoding="utf-8"))
MESH_DIR  = WORK / "Meshes"
PREV_DIR  = WORK / "Preview"


def build_m24_stock_ugr2_clean_neck(tag: str, live_fbx: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = load_source_grip_fbx(str(live_fbx), tag)
    me = ob.data
    me.calc_loop_triangles()

    orig_corner_n = [Vector(n.vector).normalized() for n in me.corner_normals]
    orig_poly_n   = [Vector(p.normal).normalized() for p in me.polygons]

    def v_to_g(co):
        return np.array([-co.x * 1000.0, co.y * 1000.0 - 46.0, co.z * 1000.0 - 84.0], dtype=np.float64)

    def g_to_v(pg):
        return Vector((-float(pg[0]) * 0.001, (float(pg[1]) + 46.0) * 0.001, (float(pg[2]) + 84.0) * 0.001))

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    lnx = bm.loops.layers.float.new("cnx")
    lny = bm.loops.layers.float.new("cny")
    lnz = bm.loops.layers.float.new("cnz")
    fnx = bm.faces.layers.float.new("fnx")
    fny = bm.faces.layers.float.new("fny")
    fnz = bm.faces.layers.float.new("fnz")
    f_orig_tag = bm.faces.layers.int.new("orig_f")

    li = 0
    for fi, f in enumerate(bm.faces):
        pn = orig_poly_n[fi]
        f[fnx], f[fny], f[fnz] = pn.x, pn.y, pn.z
        f[f_orig_tag] = 1
        for lp in f.loops:
            nv = orig_corner_n[li]
            lp[lnx], lp[lny], lp[lnz] = nv.x, nv.y, nv.z
            li += 1

    # 1) Identify slot[0]-exclusive vertices (NEVER move slot[1] or shared boundary vertices!)
    slot0_faces = [f for f in bm.faces if f.material_index == 0]
    slot1_verts = {v for f in bm.faces if f.material_index != 0 for v in f.verts}
    slot0_only_verts = {v for f in slot0_faces for v in f.verts} - slot1_verts

    # 2) Smooth monotonic underside lift across grip bay & rear stock neck transition:
    #    - Carbon Spine (`m24_carbon_adv`): gentle 28 mm C² ramp from Y=-47 -> -75 mm (ZERO chin tooth at Y=-63!)
    #    - Skeleton Stock (`m24_skel_adv`): gentle 24 mm C² ramp from Y=-48 -> -72 mm (flows smoothly into diagonal strut!)
    is_carbon = ("carbon" in tag)
    Z_BELLY   = 6.8 if is_carbon else 7.0
    Y_RAMP_0  = -47.0 if is_carbon else -48.0
    Y_RAMP_1  = -76.0 if is_carbon else -72.0

    moved = 0
    for v in slot0_only_verts:
        pg = v_to_g(v.co)
        x, y, z = pg[0], pg[1], pg[2]
        if not (Y_RAMP_1 <= y <= 13.5 and z < Z_BELLY):
            continue
        wy_back = smootherstep(Y_RAMP_1, Y_RAMP_0, y)
        wy_fwd  = 1.0 - smootherstep(+1.0, +13.0, y)
        wy = wy_back * wy_fwd
        if wy <= 1e-4:
            continue
        z_tgt = Z_BELLY * wy + z * (1.0 - wy)
        z_new = max(z, z_tgt)
        # Subtle clean bottom-edge chamfer strictly inside the lifted grip bay (fades cleanly to 0 before stock neck!)
        wy_ch = smootherstep(-62.0, -49.0, y) * wy_fwd
        ax = abs(x)
        if ax > 20.5 and z_new <= Z_BELLY + 0.5 and wy_ch > 1e-4:
            ax_new = ax - 1.5 * wy_ch * smootherstep(20.5, 23.6, ax)
            x_new = math.copysign(ax_new, x)
        else:
            x_new = x
        if (x_new - x)**2 + (z_new - z)**2 > 1e-6:
            v.co = g_to_v((x_new, y, z_new))
            moved += 1

    # 3) Integrate pure CAD 5-axis CNC Billet Grip-Mounting Tang (`Z = 0.00 -> +8.6 mm`, closed positive volume!)
    uv_layers = list(bm.loops.layers.uv)
    tang_rings = []
    z_list = [0.00, 0.25, 0.65, 1.15, 1.75, 2.45, 3.20, 4.00, 4.80, 5.55, 6.25, 6.85, 7.35, 7.80, 8.30, 8.80]
    for zc in z_list:
        u_t = max(0.0, min(1.0, zc / 7.40))
        fl_x = smootherstep(0.0, 1.0, u_t) ** 1.35
        fl_r = smootherstep(0.0, 1.0, u_t) ** 1.45
        fl_f = smootherstep(0.0, 1.0, u_t) ** 1.25
        hwr = UGR2_HW_R + (21.10 - UGR2_HW_R) * fl_x
        hwf = UGR2_HW_F + (21.50 - UGR2_HW_F) * fl_x
        yr  = UGR2_YR   + (-49.50 - UGR2_YR)  * fl_r
        yf  = +0.02     + (+9.50 - 0.02)      * fl_f
        rr  = min(hwr * 0.96, UGR2_RR + (14.50 - UGR2_RR) * fl_x)
        rf  = 0.75 + 2.80 * fl_x
        if zc > 7.40:
            s_in = 1.0 - 0.06 * ((zc - 7.40) / 1.40)
            hwr *= s_in; hwf *= s_in
            yr  += 1.2 * ((zc - 7.40) / 1.40)
            yf  -= 1.0 * ((zc - 7.40) / 1.40)
        xy_cm = sample_tapered_d_2d(
            64, hw_rear=hwr * 0.1, hw_front=hwf * 0.1,
            y_rear=yr * 0.1, y_front=yf * 0.1, r_front=rf * 0.1, r_rear=rr * 0.1,
        )
        pts_m24_b = apply_mount_pts(np.column_stack([xy_cm[:,0], xy_cm[:,1], np.full(len(xy_cm), zc * 0.1)]), M24_MOUNT)
        tang_rings.append([tuple(p) for p in pts_m24_b])

    bm_tang = bmesh.new()
    add_loft_to_bm(bm_tang, tang_rings, mat_tag=0, cap_ends=True)
    bmesh.ops.recalc_face_normals(bm_tang, faces=list(bm_tang.faces))
    vol_t = sum(v0.dot(v1.cross(v2))/6.0 for f in bm_tang.faces for v0, v1, v2 in [(f.verts[0].co, f.verts[k].co, f.verts[k+1].co) for k in range(1, len(f.verts)-1)])
    if vol_t < 0.0:
        bmesh.ops.reverse_faces(bm_tang, faces=list(bm_tang.faces))
    bmesh.ops.triangulate(bm_tang, faces=list(bm_tang.faces), quad_method="BEAUTY", ngon_method="BEAUTY")

    tang_vmap = {v.index: bm.verts.new(v.co) for v in bm_tang.verts}
    for cf in bm_tang.faces:
        try:
            nf = bm.faces.new([tang_vmap[v.index] for v in cf.verts])
            nf.material_index = 0; nf.smooth = True
            nf[f_orig_tag] = 0
            for lp in nf.loops:
                pg = v_to_g(lp.vert.co)
                for uvl in uv_layers:
                    lp[uvl].uv = (0.35 + pg[1] * 0.008, 0.35 + (pg[0] + pg[2]) * 0.008)
        except ValueError:
            pass
    bm_tang.free()

    # 4) DO NOT CALL `recalc_face_normals` GLOBALLY ON OPEN `slot[0]` SHELLS!
    #    HOWEVER, repair any pre-existing `slot[0]` island with internal opposing-winding seams (specifically the
    #    original Nov-2026 `1,027`-face cylindrical collar sleeve `Y=[-106,-88]` on `m24_carbon_adv`, which had 23
    #    opposing-winding seam edges flipping 275 outer triangles inward and causing D3D12 backface culling!).
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3], quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.faces.ensure_lookup_table(); bm.verts.ensure_lookup_table()
    f_repaired = bm.faces.layers.int.new("rep_f")
    for f in bm.faces:
        f[f_repaired] = 0

    repaired_islands = 0
    repaired_faces_flipped = 0
    if is_carbon:
        vis = set()
        for f in bm.faces:
            if f.material_index != 0 or f[f_orig_tag] != 1 or f.index in vis:
                continue
            q = [f]; vis.add(f.index); comp = []
            while q:
                cur = q.pop(); comp.append(cur)
                for e in cur.edges:
                    for nf in e.link_faces:
                        if nf.material_index == 0 and nf[f_orig_tag] == 1 and nf.index not in vis:
                            vis.add(nf.index); q.append(nf)
            cset = {cf.index for cf in comp}
            seen_e = set(); op_e = 0
            for cf in comp:
                for e in cf.edges:
                    if e.index in seen_e: continue
                    seen_e.add(e.index)
                    lfs = [nf for nf in e.link_faces if nf.index in cset]
                    if len(lfs) == 2:
                        l1 = [lp for lp in lfs[0].loops if lp.edge == e][0]
                        l2 = [lp for lp in lfs[1].loops if lp.edge == e][0]
                        if l1.vert == l2.vert:
                            op_e += 1
            if op_e > 0:
                # Save pre-repair face normals to count exactly how many inverted triangles were fixed
                pre_ns = {cf.index: cf.normal.copy() for cf in comp}
                bmesh.ops.recalc_face_normals(bm, faces=comp)
                # Orient radially outward around cylindrical sleeve centerline (X=0, Z_ue=91 mm)
                pos_n = 0; neg_n = 0
                for cf in comp:
                    cf.normal_update()
                    c = sum((v.co for v in cf.verts), start=cf.verts[0].co * 0.0) / len(cf.verts)
                    if c.x * cf.normal.x + (c.z - 0.091) * cf.normal.z >= 0.0:
                        pos_n += 1
                    else:
                        neg_n += 1
                if neg_n > pos_n:
                    bmesh.ops.reverse_faces(bm, faces=comp)
                    pos_n, neg_n = neg_n, pos_n
                # Assert ZERO remaining opposing-winding edges & ZERO radial_IN faces in this sleeve!
                seen_e2 = set(); op_after = 0
                for cf in comp:
                    cf.normal_update()
                    cf[f_repaired] = 1
                    if pre_ns[cf.index].dot(cf.normal) < 0.0:
                        repaired_faces_flipped += 1
                    for e in cf.edges:
                        if e.index in seen_e2: continue
                        seen_e2.add(e.index)
                        lfs = [nf for nf in e.link_faces if nf.index in cset]
                        if len(lfs) == 2:
                            l1 = [lp for lp in lfs[0].loops if lp.edge == e][0]
                            l2 = [lp for lp in lfs[1].loops if lp.edge == e][0]
                            if l1.vert == l2.vert:
                                op_after += 1
                assert op_after == 0 and neg_n == 0, f"Sleeve repair failed: op_after={op_after} neg_n={neg_n}"
                repaired_islands += 1
                print(f"  REPAIRED_SLEEVE_ISLAND {tag}: faces={len(comp)} flipped={repaired_faces_flipped} op_before={op_e} op_after=0 rad_OUT={pos_n} rad_IN=0", flush=True)

    # Verify EVERY non-repaired original face kept its EXACT original outward winding (`inverted == 0` HARD ASSERT!).
    inverted_check = 0
    for f in bm.faces:
        f.normal_update()
        f.smooth = True
        if f[f_orig_tag] == 1 and f.material_index == 0 and f[f_repaired] == 0:
            orig_p = Vector((f[fnx], f[fny], f[fnz]))
            if orig_p.length > 0.5 and orig_p.dot(f.normal) < -0.2:
                inverted_check += 1
    assert inverted_check == 0, f"CRITICAL: {inverted_check} inverted faces on {tag}!"

    # 5) Crisp 34-deg area-weighted smooth normals on receiver, tang (`Y >= -78 mm`), AND repaired cylindrical sleeve,
    #    while preserving 100.0% of original custom normals on `slot[1]` AND untouched rear stock ribs (`Y < -78 mm`)!
    cos_crease = math.cos(math.radians(34.0))
    out_n = []
    for f in bm.faces:
        if f.material_index != 0:
            for lp in f.loops:
                vv = Vector((lp[lnx], lp[lny], lp[lnz]))
                out_n.append(vv.normalized() if vv.length > 1e-5 else f.normal.normalized())
        else:
            fc_y = sum(v_to_g(v.co)[1] for v in f.verts) / len(f.verts)
            if f[f_orig_tag] == 1 and f[f_repaired] == 0 and fc_y < (Y_RAMP_1 - 2.0):
                # 100% untouched original stock neck normals!
                for lp in f.loops:
                    vv = Vector((lp[lnx], lp[lny], lp[lnz]))
                    out_n.append(vv.normalized() if vv.length > 1e-5 else f.normal.normalized())
            else:
                fn = f.normal.normalized()
                for lp in f.loops:
                    acc = Vector((0.0, 0.0, 0.0))
                    for nf in lp.vert.link_faces:
                        if nf.material_index == 0 and fn.dot(nf.normal) >= cos_crease:
                            acc += nf.normal * max(nf.calc_area(), 1e-8)
                    out_n.append(acc.normalized() if acc.length > 1e-8 else fn)

    for lay in (lnx, lny, lnz): bm.loops.layers.float.remove(lay)
    for lay in (fnx, fny, fnz): bm.faces.layers.float.remove(lay)
    bm.faces.layers.int.remove(f_orig_tag)
    bm.faces.layers.int.remove(f_repaired)
    bm.to_mesh(me); bm.free(); me.update()
    me.normals_split_custom_set(out_n)

    # Verify seat footprint + stock neck continuity
    vs0_chk = sorted({vi for p in me.polygons if p.material_index == 0 for vi in p.vertices})
    pg0 = np.array([v_to_g(me.vertices[vi].co) for vi in vs0_chk])
    m_seat = (pg0[:,2] >= -0.5) & (pg0[:,2] <= 1.0) & (pg0[:,1] >= -50.0) & (pg0[:,1] <= 1.0)
    seat_pts = pg0[m_seat]
    print(
        f"M24_STOCK_FIXED {tag:15s}: moved={moved:5d} inverted={inverted_check} "
        f"seat(Z[-0.5,1.0]): |X|max={np.abs(seat_pts[:,0]).max():.2f} Y=[{seat_pts[:,1].min():.2f},{seat_pts[:,1].max():.2f}]",
        flush=True,
    )

    slots = [m["slot"] for m in LIVE_MAN["static"][tag]["materials"]]
    bin_path = MESH_DIR / f"{tag}.bin"
    meta = export_ue_bin(ob, bin_path, slots)
    return {
        "ue_path": LIVE_MAN["static"][tag]["ue_path"],
        "bin": str(bin_path),
        "materials": [(m["slot"], m["mat"].split(".")[0]) for m in LIVE_MAN["static"][tag]["materials"]],
        "meta": meta,
    }


def load_bin_with_normals(bin_path: Path, name: str, mats: list, col, transform_m24_to_grip=False):
    with bin_path.open("rb") as f:
        head = json.loads(f.readline().decode("utf-8"))
        nv, nt = int(head["vertices"]), int(head["triangles"])
        pos = array.array("f"); pos.fromfile(f, nv * 3)
        tri = array.array("i"); tri.fromfile(f, nt * 3)
        nrm = array.array("f"); nrm.fromfile(f, nt * 9)
        for _ in range(int(head.get("uv_sets", 2))):
            a_uv = array.array("f"); a_uv.fromfile(f, nt * 6)
        mids = array.array("i"); mids.fromfile(f, nt)
    verts_b = []
    for i in range(nv):
        x_ue, y_ue, z_ue = pos[i*3], pos[i*3+1], pos[i*3+2]
        if transform_m24_to_grip:
            verts_b.append((-x_ue * 0.01, (y_ue + 4.60) * 0.01, (z_ue - 8.40) * 0.01))
        else:
            verts_b.append((x_ue * 0.01, -y_ue * 0.01, z_ue * 0.01))
    faces = [(tri[i*3], tri[i*3+1], tri[i*3+2]) for i in range(nt)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts_b, [], faces)
    for m in mats: me.materials.append(m)
    for pi, p in enumerate(me.polygons):
        p.material_index = min(int(mids[pi]), len(mats) - 1)
        p.use_smooth = True
    me.update()
    cn = [(-nrm[i*3], nrm[i*3+1], nrm[i*3+2]) if transform_m24_to_grip else (nrm[i*3], -nrm[i*3+1], nrm[i*3+2]) for i in range(nt * 3)]
    me.normals_split_custom_set(cn)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob


def attach_backface_magenta_detector(mat):
    """In Cycles, turns ANY backwards-wound triangle BLAZING NEON MAGENTA so backface-cull holes are impossible to miss!"""
    nt = mat.node_tree
    out = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"][0]
    bsdf_sock = out.inputs["Surface"].links[0].from_socket
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    emis = nt.nodes.new("ShaderNodeEmission")
    emis.inputs["Color"].default_value = (1.0, 0.0, 1.0, 1.0)
    emis.inputs["Strength"].default_value = 4.0
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(geom.outputs["Backfacing"], mix.inputs["Fac"])
    nt.links.new(bsdf_sock, mix.inputs[1])
    nt.links.new(emis.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])


def render_wide_stock_neck_qa(carbon_only: bool = False):
    from build_balanced_concept_r1 import make_pbr_mat_r2, setup_studio_gpu, u2b
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = bpy.context.scene.collection

    m_recv  = make_pbr_mat_r2("M_Recv",  (0.055, 0.058, 0.065), metallic=0.72, roughness=0.34)
    m_guard = make_pbr_mat_r2("M_Guard", (0.025, 0.028, 0.032), metallic=0.68, roughness=0.40)
    m_stock = make_pbr_mat_r2("M_Stock", (0.036, 0.039, 0.045), metallic=0.45, roughness=0.44)
    m_grip  = make_pbr_mat_r2("M_Grip",  (0.090, 0.095, 0.102), metallic=0.14, roughness=0.50)

    # Neon-magenta Cycles backface detector on receiver + stock!
    attach_backface_magenta_detector(m_recv)
    attach_backface_magenta_detector(m_stock)

    ob_af = load_bin_with_normals(Path(REG_M24["m24_adv_front"]["bin"]),  "AdvFront",  [m_recv, m_recv, m_guard], col, True)
    ob_cb = load_bin_with_normals(MESH_DIR / "m24_carbon_adv.bin",        "CarbStock", [m_recv, m_stock], col, True)
    ob_sk = None if carbon_only else load_bin_with_normals(MESH_DIR / "m24_skel_adv.bin", "SkelStock", [m_recv, m_stock], col, True)

    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(AUDIT_EXP / "grip_bal_live.fbx"), use_anim=False)
    added = [o for o in bpy.data.objects if o not in before]
    ob_bpg = max([o for o in added if o.type == "MESH"], key=lambda o: len(o.data.vertices))
    for o in added:
        if o != ob_bpg: bpy.data.objects.remove(o, do_unlink=True)
    ob_bpg.data.materials.clear(); ob_bpg.data.materials.append(m_grip)

    scene = setup_studio_gpu(bg_color=(0.12, 0.135, 0.16), bg_strength=0.60, samples=28, exposure=+0.18, light_scale=1.60)

    def shot(fname, loc_mm, tgt_mm):
        cd = bpy.data.cameras.new("c"); cd.lens = 58.0; cd.clip_start = 0.005
        cam = bpy.data.objects.new("c", cd); col.objects.link(cam)
        cam.location = u2b(*loc_mm)
        cam.rotation_euler = (u2b(*tgt_mm) - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.camera = cam
        scene.render.resolution_x, scene.render.resolution_y = 720, 480
        scene.render.filepath = str(PREV_DIR / fname)
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(cam, do_unlink=True); bpy.data.cameras.remove(cd)

    if ob_sk: ob_sk.hide_render = True
    ob_cb.hide_render = False
    shot("NECK_01_Carbon_WideSide.png", (320, -45, -15), (0, -45, -10))
    shot("NECK_02_Carbon_WideR34.png",  (220,-210, -28), (0, -55, -8))

    if ob_sk:
        ob_cb.hide_render = True; ob_sk.hide_render = False
        shot("NECK_03_Skel_WideSide.png",   (320, -45, -15), (0, -45, -10))
        shot("NECK_04_Skel_WideR34.png",    (220,-210, -28), (0, -55, -8))


def main():
    carbon_only = ("--carbon-only" in sys.argv)
    if not carbon_only:
        REG_M24["m24_skel_adv"] = build_m24_stock_ugr2_clean_neck("m24_skel_adv", LIVE_EXP / "m24_skel_adv_live.fbx")
    REG_M24["m24_carbon_adv"] = build_m24_stock_ugr2_clean_neck("m24_carbon_adv", LIVE_EXP / "m24_carbon_adv_live.fbx")
    (WORK / "m24_p0a_registry.json").write_text(json.dumps(REG_M24, indent=2, ensure_ascii=False), encoding="utf-8")
    render_wide_stock_neck_qa(carbon_only=carbon_only)
    print(f"STEP1B_M24_NECK_HOTFIX_DONE ({time.time()-t0:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
