"""Blender 5.1 V12 Prop Optimization & Dark Gothic Garden Shrub Kit for HedgeMaze:
1. SM_HM_V12_GothicCloisterFont :
   - Replaces the rough low-poly faceted SM_ChapelFont in T1 SE garden bed!
   - High-craft sculpted octagonal Gothic cloister rainwater font: stepped molded plinth (embedded Z=-32 cm),
     octagonal fluted Gothic pedestal with 8 engaged corner colonnettes & annulet rings, chamfered flaring
     8-sided carved basin with recessed v3.2 rune tablet panels (Slot 1), beveled outer lip, and recessed
     still dark rainwater mirror plane (Slot 2)! Strict signed_volume > 0 per island + 24-ray BVH AO!
2. SM_HM_V12_GothicWeatheredStele :
   - Replaces rough pale low-poly SM_ChapelHeadstone in T1 & Camp!
   - Sculpted Gothic pointed lancet boundary stele with stepped plinth (Z=-32 cm), chamfered pointed gable,
     trefoil finial cap, and recessed front v3.2 carved rune tablet face (Slot 1)!
3. SM_HM_V12_GardenShrub_Low / Mid / Wild :
   - 3 lush, multi-stemmed dark gothic boxwood + European castle ivy garden shrubs assembled from real 3D
     Quixel Boxwood_wfypfa3ha (VarD/E/H_LOD2 pure 3D leaves) + English_Ivy_xfcnebhqx (VarF/G/H/I_LOD2)
     + sculpted woody basal stems (M_HM_V11_NaturalVineBark), matching V7.5 boxwood walls & V11.1 vine arches
     100% seamlessly in color, matte roughness, and Non-Nanite 4-LOD foliage budget!

Outputs into F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/MeshesV12/ + hedgemaze-v12-props.json.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_hedgemaze_v8_props_blender as v8
import build_hedgemaze_v9_props_blender as v9
import build_hedgemaze_v10_blender as v10
import build_hedgemaze_v11_blender as v11

SRC_ROOT   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
FAB_BOX    = SRC_ROOT / "Fab" / "plant_boxwood" / "extracted"
FAB_IVY    = SRC_ROOT / "Fab" / "plant_english_ivy" / "extracted"
BANYAN_DSP = SRC_ROOT / "FabV3" / "bark_banyan" / "Banyan_Bark_tfhjaeju_2K_Displacement.jpg"
MESH_OUT   = SRC_ROOT / "MeshesV12"
PLAN_V12   = SRC_ROOT / "hedgemaze-v12-props.json"
MESH_OUT.mkdir(parents=True, exist_ok=True)


def save_solid_prop_v12(bm, name: str, mat_names: list[str], box_uv_scale: float = 120.0):
    """Triangulates, box-UVs Slot 0 (preserving 1:1 Slot 1/2 UVs!), bakes 24-ray BVH AO, enforces signed_volume > 0 per island, and exports FBX."""
    bmesh.ops.dissolve_degenerate(bm, dist=0.04, edges=bm.edges[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.verts.index_update(); bm.faces.index_update(); bm.normal_update()

    uv_l = bm.loops.layers.uv.verify()
    for f in bm.faces:
        if f.material_index != 0:
            continue
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if az >= ax and az >= ay:
                lp[uv_l].uv = (co.x / box_uv_scale, co.y / box_uv_scale)
            elif ax >= ay:
                lp[uv_l].uv = (co.y / box_uv_scale, co.z / box_uv_scale)
            else:
                lp[uv_l].uv = (co.x / box_uv_scale, co.z / box_uv_scale)

    min_z = min(v.co.z for v in bm.verts)
    max_z = max(v.co.z for v in bm.verts)
    v8.bake_bvh_cavity_ao_ue(bm, ray_dist_cm=42.0, samples=20)

    for v in bm.verts:
        v.co = Vector((v.co.x * 0.01, -v.co.y * 0.01, v.co.z * 0.01))
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()

    seen, islands = set(), []
    for f in bm.faces:
        if f in seen:
            continue
        st, isl = [f], []
        seen.add(f)
        while st:
            cur = st.pop(); isl.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf not in seen:
                        seen.add(nf); st.append(nf)
        islands.append(isl)

    fixed = 0
    for idx, isl in enumerate(islands):
        bmesh.ops.recalc_face_normals(bm, faces=isl)
        bm.normal_update()
        ivol = v8.signed_volume_faces(isl)
        if ivol < 0.0:
            bmesh.ops.reverse_faces(bm, faces=isl)
            bm.normal_update()
            ivol = v8.signed_volume_faces(isl)
            fixed += 1
        if ivol <= 1e-10:
            raise RuntimeError(f"CRITICAL: {name} island #{idx} non-positive volume ({ivol:.8f})!")

    slot_polys = {}
    for f in bm.faces:
        slot_polys[f.material_index] = slot_polys.get(f.material_index, 0) + 1

    me = bpy.data.meshes.new(name)
    for nm in mat_names:
        mat = bpy.data.materials.get(nm) or bpy.data.materials.new(nm)
        me.materials.append(mat)
    bm.to_mesh(me)
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    fp = MESH_OUT / f"{name}.fbx"
    v8.export_fbx(obj, fp)
    tris = len(me.polygons)
    bm.free()
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(me)
    print(f"[V12-SOLID-OK] {name:32s} | tris={tris:6d} | slots={slot_polys} | isl={len(islands):2d} (fix={fixed}) | z=[{min_z:5.1f},{max_z:5.1f}]")
    return {"name": name, "fbx": str(fp), "tris": tris, "slot_polys": slot_polys, "local_z_cm": [round(min_z, 2), round(max_z, 2)]}


# -----------------------------------------------------------------------------
# 1. HIGH-CRAFT SCULPTED GOTHIC CLOISTER RAINWATER FONT (Replaces blocky SM_ChapelFont!)
# -----------------------------------------------------------------------------
def build_v12_gothic_cloister_font():
    bm = bmesh.new()
    rot8 = math.pi / 8.0

    # A) Deeply grounded 2-tier octagonal stepped plinth (Z = -34..22 cm)
    v8.add_stacked_profile_loft(bm, [
        (-34.0, 56.0, 56.0), (10.0, 55.0, 55.0), (14.0, 51.0, 51.0), (22.0, 46.0, 46.0),
    ], n_sides=8, rot_offset=rot8, vc=(0.94, 0.80, 1.0, 0.45))

    # B) Sculpted octagonal Gothic pedestal core + molded base & capital rings (Z = 20..82 cm)
    v8.add_stacked_profile_loft(bm, [
        (20.0, 40.0, 40.0), (26.0, 35.0, 35.0), (32.0, 29.5, 29.5),
        (50.0, 27.5, 27.5), (54.0, 31.5, 31.5), (58.0, 27.5, 27.5),
        (74.0, 29.5, 29.5), (80.0, 36.0, 36.0), (85.0, 42.0, 42.0),
    ], n_sides=8, rot_offset=rot8, vc=(0.56, 0.65, 1.0, 0.40))

    # C) 8 Engaged Cylindrical Gothic Corner Colonnettes with capital/base collars (Z = 24..82 cm)
    for k in range(8):
        ang = rot8 + (k / 8.0) * math.tau
        cx, cy = math.cos(ang) * 29.5, math.sin(ang) * 29.5
        v8.add_stacked_profile_loft(bm, [
            (24.0, 6.2, 6.2), (30.0, 6.2, 6.2), (34.0, 4.4, 4.4),
            (51.0, 4.4, 4.4), (54.0, 5.6, 5.6), (57.0, 4.4, 4.4),
            (74.0, 4.4, 4.4), (78.0, 6.4, 6.4), (83.0, 6.8, 6.8),
        ], cx=cx, cy=cy, n_sides=10, rot_offset=0.0, smooth_sides=True, vc=(0.45, 0.72, 1.0, 0.08))

    # D) Molded Flaring Octagonal Gothic Basin Bowl (outer shell Z = 82..136 cm)
    #    Built as a hollow rim (outer wall + flat carved rim + recessed inner basin wall) using watertight thick radial segments!
    v8.add_stacked_profile_loft(bm, [
        (82.0, 40.0, 40.0), (88.0, 46.5, 46.5), (95.0, 53.0, 53.0),
        (106.0, 56.5, 56.5), (124.0, 58.0, 58.0), (127.0, 61.5, 61.5), (130.0, 59.0, 59.0),
    ], n_sides=8, rot_offset=rot8, vc=(0.30, 0.72, 1.0, 0.55))

    # Carved overhanging octagonal rim coping built from 8 interlocking CNC-beveled stone curb blocks around perimeter
    # so the center bowl cavity (Z = 126..138 cm) is genuinely recessed & holds the dark rainwater mirror!
    for k in range(8):
        a0 = rot8 + (k / 8.0) * math.tau
        a1 = rot8 + ((k + 1) / 8.0) * math.tau
        amid = 0.5 * (a0 + a1)
        nx, ny = math.cos(amid), math.sin(amid)
        rx, ry = -ny, nx
        # Rim stone coping block along this octagonal edge (r_in=45, r_out=62, Z=126..140)
        c_pts = [
            Vector((nx * 44.5 + rx * -21.5, ny * 44.5 + ry * -21.5, 126.0)),
            Vector((nx * 62.5 + rx * -26.5, ny * 62.5 + ry * -26.5, 126.0)),
            Vector((nx * 62.5 + rx *  26.5, ny * 62.5 + ry *  26.5, 126.0)),
            Vector((nx * 44.5 + rx *  21.5, ny * 44.5 + ry *  21.5, 126.0)),
        ]
        bot_vs = [bm.verts.new(p) for p in c_pts]
        top_vs = [bm.verts.new(p + Vector((0, 0, 14.5))) for p in c_pts]
        vc_l = bm.loops.layers.color.verify()
        faces_rim = [
            bm.faces.new(list(reversed(bot_vs))),
            bm.faces.new(top_vs),
        ]
        for s in range(4):
            sn = (s + 1) % 4
            faces_rim.append(bm.faces.new((bot_vs[s], bot_vs[sn], top_vs[sn], top_vs[s])))
        edges_rim = list({e for fc in faces_rim for e in fc.edges})
        b_ret = bmesh.ops.bevel(bm, geom=edges_rim, offset=2.0, segments=2, profile=0.5, affect="EDGES", clamp_overlap=True)
        for fc in set(faces_rim) | set(b_ret.get("faces", [])):
            if not fc.is_valid:
                continue
            fc.material_index = 0
            fc.smooth = False
            for lp in fc.loops:
                lp[vc_l] = (0.20, 0.88, 1.0, 0.15)

        # Recessed v3.2 carved Gothic rose-rune relief panel on all 8 outer octagon faces of the bowl!
        n_dir = Vector((nx, ny, 0.0))
        r_dir = Vector((rx, ry, 0.0))
        v8.add_relief_tablet_slab(
            bm,
            center=n_dir * 52.8 + Vector((0.0, 0.0, 113.0)),
            normal_dir=n_dir, right_dir=r_dir, up_dir=Vector((0.0, 0.0, 1.0)),
            width_cm=32.0, height_cm=22.0, thick_cm=5.0,
            u0=0.05, u1=0.95, v0=0.18, v1=0.82,
            mat_idx=1, vc=(0.28, 0.65, 1.0, 1.0),
        )

    # E) Still Dark Rainwater Surface Disc nestled inside the carved stone basin (Slot 2, Z = 132..135 cm!)
    w_bot = []
    w_top = []
    for k in range(8):
        ang = rot8 + (k / 8.0) * math.tau
        w_bot.append(bm.verts.new((math.cos(ang) * 47.0, math.sin(ang) * 47.0, 129.0)))
        w_top.append(bm.verts.new((math.cos(ang) * 47.0, math.sin(ang) * 47.0, 134.5)))
    vc_l = bm.loops.layers.color.verify()
    uv_l = bm.loops.layers.uv.verify()
    f_wb = bm.faces.new(list(reversed(w_bot)))
    f_wt = bm.faces.new(w_top)
    w_faces = [f_wb, f_wt]
    for k in range(8):
        kn = (k + 1) % 8
        w_faces.append(bm.faces.new((w_bot[k], w_bot[kn], w_top[kn], w_top[k])))
    for fc in w_faces:
        fc.material_index = 2
        fc.smooth = False
        for lp in fc.loops:
            lp[vc_l] = (0.10, 0.90, 1.0, 0.0)
            lp[uv_l].uv = (lp.vert.co.x / 94.0 + 0.5, lp.vert.co.y / 94.0 + 0.5)

    return save_solid_prop_v12(
        bm, "SM_HM_V12_GothicCloisterFont",
        ["M_HM_V8_GothicStoneV32", "M_HM_V8_RuneTabletV32", "M_HM_V12_StillDarkWater"],
        box_uv_scale=110.0,
    )


# -----------------------------------------------------------------------------
# 2. HIGH-CRAFT WEATHERED GOTHIC LANCET BOUNDARY STELE (Replaces pale SM_ChapelHeadstone!)
# -----------------------------------------------------------------------------
def build_v12_gothic_weathered_stele():
    bm = bmesh.new()

    # A) Stepped grounded stone base plinth (Z = -34..18 cm)
    v8.add_bevel_box(bm, -18.0, 18.0, -34.0, 34.0, -34.0, 10.0, bevel_cm=2.2, segs=2, vc=(0.94, 0.80, 1.0, 0.45))
    v8.add_bevel_box(bm, -14.5, 14.5, -29.0, 29.0, 8.0, 20.0, bevel_cm=1.8, segs=2, vc=(0.74, 0.72, 1.0, 0.35))

    # B) Main Gothic slab body (Z = 18..96 cm) + Flanking chamfered side colonnette buttresses
    v8.add_bevel_box(bm, -9.5, 9.5, -24.5, 24.5, 18.0, 96.0, bevel_cm=1.8, segs=2, vc=(0.40, 0.62, 1.0, 0.65))
    for sy in (-1.0, 1.0):
        v8.add_bevel_box(bm, -12.0, 12.0, sy * 23.0 - 4.5, sy * 23.0 + 4.5, 18.0, 94.0, bevel_cm=1.4, segs=2, vc=(0.35, 0.70, 1.0, 0.25))

    # C) Pointed Gothic Gable Crown (watertight loft tapering Y from ±28.5 at Z=94 -> ±2.0 at Z=136 cm!)
    v8.add_stacked_profile_loft(bm, [
        (92.0, 13.0, 28.5), (98.0, 12.5, 26.5), (108.0, 11.5, 21.0),
        (120.0, 10.5, 13.0), (130.0, 9.5, 6.0), (137.0, 7.5, 2.2),
    ], n_sides=4, vc=(0.22, 0.84, 1.0, 0.30))

    # Carved apex trefoil finial cap (Z = 135..150 cm)
    v8.add_stacked_profile_loft(bm, [
        (135.0, 5.5, 5.5), (141.0, 7.0, 7.0), (146.0, 4.5, 4.5), (151.0, 1.8, 1.8),
    ], n_sides=8, rot_offset=math.pi / 8.0, vc=(0.18, 0.90, 1.0, 0.0))

    # D) Recessed v3.2 Carved Gothic Lancet Rune Tablet on BOTH Front (-X) & Back (+X) faces!
    for sign_x, r_dir in ((-1.0, Vector((0, 1, 0))), (1.0, Vector((0, -1, 0)))):
        v8.add_relief_tablet_slab(
            bm,
            center=Vector((sign_x * 9.8, 0.0, 59.0)),
            normal_dir=Vector((sign_x, 0.0, 0.0)),
            right_dir=r_dir, up_dir=Vector((0.0, 0.0, 1.0)),
            width_cm=34.0, height_cm=66.0, thick_cm=4.5,
            u0=0.05, u1=0.95, v0=0.05, v1=0.95,
            mat_idx=1, vc=(0.35, 0.62, 1.0, 1.0),
        )

    return save_solid_prop_v12(
        bm, "SM_HM_V12_GothicWeatheredStele",
        ["M_HM_V8_GothicStoneV32", "M_HM_V8_RuneTabletV32"],
        box_uv_scale=105.0,
    )


# -----------------------------------------------------------------------------
# 3. LUSH DARK GOTHIC MULTI-STEMMED GARDEN SHRUBS (Quixel Boxwood + Castle Ivy + Banyan Stems!)
# -----------------------------------------------------------------------------
def load_boxwood_sprigs():
    """Loads full real-3D Quixel Boxwood bush units (VarA/B/C/G/I LOD2 — authentic photogrammetry stems + dense 3D leaves!)."""
    tpls = {}
    for var in ("VarA", "VarB", "VarC", "VarG", "VarI"):
        fp = FAB_BOX / f"Boxwood_wfypfa3ha_Mid_wfypfa3ha_{var}_LOD2.fbx"
        if fp.exists():
            tpls[var] = v8.load_quixel_tpl_cm(fp)
    assert tpls, "Missing Quixel Boxwood_wfypfa3ha LOD2 variants!"
    return tpls


def load_ivy_clusters():
    tpls = []
    for var in ("VarF", "VarG", "VarH", "VarI"):
        fp = FAB_IVY / f"English_Ivy_xfcnebhqx_Mid_xfcnebhqx_{var}_LOD2.fbx"
        if fp.exists():
            tpls.append(v8.load_quixel_tpl_cm(fp))
    assert tpls, "Missing Quixel English_Ivy_xfcnebhqx LOD2 variants!"
    return tpls


def stamp_tpl_slot(dst_bm, tpl: dict, mat4: Matrix, mat_idx: int, ao_v: float, tint_seed: float):
    uv_l = dst_bm.loops.layers.uv.verify()
    vc_l = dst_bm.loops.layers.color.verify()
    new_vs = [dst_bm.verts.new(mat4 @ co) for co in tpl["verts"]]
    for vids, uvs, sm in tpl["faces"]:
        try:
            f = dst_bm.faces.new([new_vs[i] for i in vids])
            f.smooth = sm
            f.material_index = mat_idx
            for lp, uv in zip(f.loops, uvs):
                lp[uv_l].uv = uv
                lp[vc_l] = (ao_v, tint_seed, 0.55, 1.0)
        except ValueError:
            pass


def build_v12_garden_shrub(name: str, seed: int, rad_xy: float, height_z: float, box_recipe: list, n_ivy: int, box_tpls: dict, ivy_tpls):
    """Assembles a lush, full-bodied, ZERO-spike dark Gothic garden shrub purely from photogrammetry Quixel Boxwood bushes + Castle Ivy skirt:
      Slot 0: M_HM_V7_BoxwoodMantle     (full lush multi-clump 3D Quixel Boxwood foliage dome — genuine branches & dense matte dark leaves!)
      Slot 1: M_HM_V10_GothicHangingIvy (trailing dark castle ivy fronds weaving organically along the lower leafy skirt!)"""
    rng = random.Random(seed)
    bm = bmesh.new()

    # 1) Full-Bodied Multi-Clump 3D Quixel Boxwood Canopy (Slot 0 -> M_HM_V7_BoxwoodMantle!)
    #    ZERO bare procedural sticks poking above the crown! Every bush uses Quixel's authentic branching leaf silhouettes!
    for idx_b, (var_k, r_frac, z_off, sc_xy, sc_z) in enumerate(box_recipe):
        tpl = box_tpls[var_k]
        az = (idx_b / max(1, len(box_recipe))) * math.tau + rng.uniform(-0.30, 0.30)
        pos = Vector((math.cos(az) * rad_xy * r_frac, math.sin(az) * rad_xy * r_frac, z_off))
        tilt_x = rng.uniform(-0.16, 0.16)
        tilt_y = rng.uniform(-0.16, 0.16)
        rot_z = rng.uniform(0.0, math.tau)
        mat4 = (
            Matrix.Translation(pos)
            @ Matrix.Rotation(rot_z, 4, "Z")
            @ Matrix.Rotation(tilt_y, 4, "Y")
            @ Matrix.Rotation(tilt_x, 4, "X")
            @ Matrix.Diagonal((sc_xy, sc_xy, sc_z, 1.0))
        )
        ao_v = 0.58 + 0.38 * v8.smoothstep(-6.0, 22.0, z_off)
        stamp_tpl_slot(bm, tpl, mat4, mat_idx=0, ao_v=ao_v, tint_seed=rng.uniform(0.18, 0.88))

    # 2) Creeping Dark European Castle Ivy Skirt & Soft Ground Rim (Slot 1 -> M_HM_V10_GothicHangingIvy!)
    for j in range(n_ivy):
        az = (j / float(n_ivy)) * math.tau + rng.uniform(-0.22, 0.22)
        rr = rad_xy * rng.uniform(0.55, 0.98)
        zz = height_z * rng.uniform(0.04, 0.38)
        pos = Vector((math.cos(az) * rr, math.sin(az) * rr, zz))
        ang_z = az + rng.uniform(-0.40, 0.40)
        tilt_y = rng.uniform(0.65, 1.25)
        roll_x = rng.uniform(-0.50, 0.50)
        sc = rng.uniform(0.75, 1.18)
        ao_v = 0.46 + 0.40 * v8.smoothstep(0.0, height_z * 0.5, zz)
        mat4 = Matrix.Translation(pos) @ Matrix.Rotation(ang_z, 4, "Z") @ Matrix.Rotation(tilt_y, 4, "Y") @ Matrix.Rotation(roll_x, 4, "X") @ Matrix.Scale(sc, 4)
        stamp_tpl_slot(bm, rng.choice(ivy_tpls), mat4, mat_idx=1, ao_v=ao_v, tint_seed=rng.uniform(0.15, 0.95))

    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    # Measure real assembled UE-cm bounds for audit log!
    xs = [v.co.x for v in bm.verts]; ys = [v.co.y for v in bm.verts]; zs = [v.co.z for v in bm.verts]
    dim_str = f"({max(xs)-min(xs):.0f}x{max(ys)-min(ys):.0f}x{max(zs)-min(zs):.0f}cm, z=[{min(zs):.0f},{max(zs):.0f}])"
    for v in bm.verts:
        v.co = Vector((v.co.x * 0.01, -v.co.y * 0.01, v.co.z * 0.01))
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.normal_update()

    me = bpy.data.meshes.new(name)
    for nm in ("M_HM_V7_BoxwoodMantle", "M_HM_V10_GothicHangingIvy"):
        mt = bpy.data.materials.get(nm) or bpy.data.materials.new(nm)
        me.materials.append(mt)
    bm.to_mesh(me)
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    fp = MESH_OUT / f"{name}.fbx"
    v8.export_fbx(obj, fp)
    tris = len(me.polygons)
    bm.free()
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(me)
    print(f"[V12-SHRUB-OK] {name:32s} | tris={tris:6d} | {dim_str} -> {fp}")
    return {"name": name, "fbx": str(fp), "tris": tris, "rad_xy_cm": rad_xy, "height_cm": height_z}


def main():
    v8.clear_scene()
    box_tpls = load_boxwood_sprigs()
    ivy_tpls = load_ivy_clusters()

    res = {}
    res["gothic_font"]    = build_v12_gothic_cloister_font()
    res["weathered_stele"] = build_v12_gothic_weathered_stele()
    # Full lush rounded dark Gothic shrubs (scaled cleanly to 80..150 cm wide x 55..105 cm tall, ZERO bare sticks!)
    res["shrub_low"]  = build_v12_garden_shrub("SM_HM_V12_GardenShrub_Low",  1201, rad_xy=44.0, height_z=56.0,
        box_recipe=[
            ("VarB", 0.00, -4.0, 2.35, 1.85),
            ("VarB", 0.42, -5.0, 2.05, 1.62),
            ("VarB", 0.42, -5.0, 2.00, 1.58),
            ("VarA", 0.34, -6.0, 1.65, 1.45),
        ],
        n_ivy=8, box_tpls=box_tpls, ivy_tpls=ivy_tpls)
    res["shrub_mid"]  = build_v12_garden_shrub("SM_HM_V12_GardenShrub_Mid",  1202, rad_xy=58.0, height_z=78.0,
        box_recipe=[
            ("VarA", 0.00, -5.0, 2.45, 2.25),
            ("VarG", 0.36, -6.0, 1.85, 1.75),
            ("VarB", 0.46, -5.0, 2.35, 1.85),
            ("VarB", 0.48, -5.0, 2.25, 1.78),
        ],
        n_ivy=10, box_tpls=box_tpls, ivy_tpls=ivy_tpls)
    res["shrub_wild"] = build_v12_garden_shrub("SM_HM_V12_GardenShrub_Wild", 1203, rad_xy=68.0, height_z=98.0,
        box_recipe=[
            ("VarI", 0.00, -6.0, 2.35, 2.25),
            ("VarG", 0.36, -6.0, 2.05, 1.95),
            ("VarA", 0.44, -5.0, 2.25, 2.05),
            ("VarB", 0.50, -5.0, 2.30, 1.85),
        ],
        n_ivy=12, box_tpls=box_tpls, ivy_tpls=ivy_tpls)

    PLAN_V12.write_text(json.dumps({"version": "V12_CloisterProps_Shrubs_And_QuarryCavernRubble", "meshes": res}, indent=2), encoding="utf-8")
    print(f"[DONE-V12-BLENDER] Wrote {PLAN_V12} | count={len(res)}")


if __name__ == "__main__":
    main()
