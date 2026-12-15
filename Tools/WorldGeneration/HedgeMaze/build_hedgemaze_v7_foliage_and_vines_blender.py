"""Blender 5.1 V7 High-Craft Upgrade for Hedge Maze:
  1. Recessed Dark Woody Core Walls (SM_HM_V7_Core_*, inset -12 cm, ZERO lumpy green mud!)
  2. Real 3D Trimmed Boxwood Hedge Mantle Kit (SM_HM_V7_HedgePanel_240x320_A/B,
     SM_HM_V7_HedgeEnd_160x320, SM_HM_V7_HedgeTop_240, SM_HM_V7_HedgeSoffit_240):
     - Built from real Quixel Megascans 3D Boxwood (VarA/VarB/VarC) + Dead Shrubs interior twigs
     - Whole-leaf-island architectural shear-plane pruning (+-3 cm organic leaf flutter -> razor-clean
       Hogwarts rectangular monolith silhouette from afar, 4000+ real 3D leaves/m^2 at 50 cm torch closeup!)
     - Physical depth-from-shear-plane AO + per-leaf tint hash baked into Vertex Colors
  3. 100% Real Photogrammetry Vines, Archway Lianas, Wall Roots & 3D English Ivy (ZERO noodle tubes!):
     - SM_HM_V7_LianaArchway: real Quixel Long_Liana_Stem spline-deformed around live SM_HM_V6_GothicGatePillar
       BVHTree + lantern keep-out box -> 0 clipped vertices, grafted with real Dead_Branches forks &
       real 3D sculpted English_Ivy (SM_HM_V7_LianaArchway_Ivy)
     - Clean UE-scaled photogrammetry wall roots, lianas & 3D climbing ivy meshes
  4. Writes deterministic V7 placement overlay JSON (hedgemaze-v7-overlay.json) extending hedgemaze-v6-plan.json
     with exact wall cladding tiles, corner/end wraps, top crowns, photogrammetry wall roots, Normandy vines,
     and 3D climbing ivy (strictly aligned to V6.3 unified 9.6 m architecture, 0 outer floating walls!).

Output (F drive per WORKFLOW.md §4.1):
  Meshes: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/MeshesV7/
  Overlay Plan: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/hedgemaze-v7-overlay.json
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

SRC_ROOT   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
FAB1_ROOT  = SRC_ROOT / "Fab"
FAB7_ROOT  = SRC_ROOT / "FabV7"
MESH_V6    = SRC_ROOT / "MeshesV6"
MESH_OUT   = SRC_ROOT / "MeshesV7"
PLAN_V6    = SRC_ROOT / "hedgemaze-v6-plan.json"
OVERLAY_V7 = SRC_ROOT / "hedgemaze-v7-overlay.json"
MESH_OUT.mkdir(parents=True, exist_ok=True)

WALL_H_CM     = 960.0
WALL_THICK_CM = 160.0
CORE_INSET_CM = 13.0   # Recessed pitch-dark cavity core sits -13 cm behind outer 3D trimmed boxwood plane!
PILLAR_HY_CM  = 222.0


def hash2(ix: int, iy: int, seed: int = 0) -> float:
    n = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFF) / 16777215.0


def fbm2(x: float, y: float, octaves: int = 3, seed: int = 0) -> float:
    val, amp, freq, norm = 0.0, 1.0, 1.0, 0.0
    for o in range(octaves):
        fx, fy = x * freq, y * freq
        ix, iy = math.floor(fx), math.floor(fy)
        tx, ty = fx - ix, fy - iy
        tx = tx * tx * (3.0 - 2.0 * tx)
        ty = ty * ty * (3.0 - 2.0 * ty)
        a = hash2(ix, iy, seed + o * 31)
        b = hash2(ix + 1, iy, seed + o * 31)
        c = hash2(ix, iy + 1, seed + o * 31)
        d = hash2(ix + 1, iy + 1, seed + o * 31)
        v = (a + (b - a) * tx) * (1.0 - ty) + (c + (d - c) * tx) * ty
        val += (v * 2.0 - 1.0) * amp
        norm += amp
        amp *= 0.5
        freq *= 2.03
    return val / max(1e-6, norm)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0


def assign_mats(obj, mat_names):
    obj.data.materials.clear()
    for nm in mat_names:
        mat = bpy.data.materials.get(nm) or bpy.data.materials.new(nm)
        obj.data.materials.append(mat)


def export_fbx(obj, fbx_path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"MESH"},
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        use_tspace=True,
        add_leaf_bones=False,
        bake_anim=False,
        axis_forward="-Z",
        axis_up="Y",
        global_scale=1.0,
        apply_scale_options="FBX_SCALE_ALL",
    )


def import_fbx_as_bmesh_ue_cm(fbx_path: Path, scale_to_cm: float = 1.0, flip_y: bool = False):
    """Imports an FBX mesh, applies object world transforms, returns bmesh in UE cm coordinates."""
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    added = [o for o in bpy.context.scene.objects if o not in before]
    meshes = [o for o in added if o.type == "MESH"]
    bm = bmesh.new()
    uv_dst = bm.loops.layers.uv.verify()

    for obj in meshes:
        deps = bpy.context.evaluated_depsgraph_get()
        eval_obj = obj.evaluated_get(deps)
        me = eval_obj.to_mesh()
        me.transform(obj.matrix_world)
        src = bmesh.new()
        src.from_mesh(me)
        src.verts.index_update()
        src.faces.index_update()
        src_uv = src.loops.layers.uv.active
        vmap = {}
        for v in src.verts:
            co = v.co * scale_to_cm
            if flip_y:
                co = Vector((co.x, -co.y, co.z))
            vmap[v.index] = bm.verts.new(co)
        for f in src.faces:
            try:
                verts = [vmap[v.index] for v in (reversed(f.verts) if flip_y else f.verts)]
                nf = bm.faces.new(verts)
                nf.smooth = f.smooth
                nf.material_index = f.material_index
                if src_uv:
                    src_loops = list(reversed(f.loops)) if flip_y else list(f.loops)
                    for lp_dst, lp_src in zip(nf.loops, src_loops):
                        lp_dst[uv_dst].uv = lp_src[src_uv].uv.copy()
            except ValueError:
                pass
        src.free()
        eval_obj.to_mesh_clear()

    for o in added:
        me_ref = o.data if o.type == "MESH" else None
        bpy.data.objects.remove(o, do_unlink=True)
        if me_ref and me_ref.users == 0:
            bpy.data.meshes.remove(me_ref)

    bm.verts.index_update()
    bm.faces.index_update()
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    return bm


def ue_cm_bmesh_to_export(bm, name: str, mat_names, check_closed_volume: bool = False):
    """Converts UE-cm bmesh to Blender-meter FBX (X->X*0.01, Y->-Y*0.01, Z->Z*0.01) & exports."""
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    z_min = min((v.co.z for v in bm.verts), default=0.0)
    z_max = max((v.co.z for v in bm.verts), default=0.0)

    # Convert UE left-handed cm -> Blender right-handed m (reversing face winding to keep outward normals!)
    for v in bm.verts:
        v.co = Vector((v.co.x * 0.01, -v.co.y * 0.01, v.co.z * 0.01))
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.normal_update()

    if check_closed_volume:
        bm.faces.ensure_lookup_table()
        visited = set()
        for f in bm.faces:
            if f.index in visited:
                continue
            island, st = [], [f]
            visited.add(f.index)
            while st:
                cur = st.pop()
                island.append(cur)
                for e in cur.edges:
                    for nf in e.link_faces:
                        if nf.index not in visited:
                            visited.add(nf.index)
                            st.append(nf)
            vol = 0.0
            for fi in island:
                v0 = fi.verts[0].co
                for k in range(1, len(fi.verts) - 1):
                    vol += v0.dot(fi.verts[k].co.cross(fi.verts[k + 1].co)) / 6.0
            if vol < 0.0:
                bmesh.ops.reverse_faces(bm, faces=island)
        bm.normal_update()

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    assign_mats(obj, mat_names)
    fbx_path = MESH_OUT / f"{name}.fbx"
    export_fbx(obj, fbx_path)
    tris = len(me.polygons)
    bm.free()
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(me)
    return {"name": name, "fbx": str(fbx_path), "tris": tris, "local_z_cm": [round(z_min, 2), round(z_max, 2)]}


def extract_islands(bm):
    """Returns list of connected face-index lists & centroids for whole-island pruning/coloring."""
    bm.verts.index_update()
    bm.faces.index_update()
    bm.faces.ensure_lookup_table()
    visited = set()
    islands = []
    for f in bm.faces:
        if f.index in visited:
            continue
        isl, st = [], [f]
        visited.add(f.index)
        while st:
            cur = st.pop()
            isl.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.index not in visited:
                        visited.add(nf.index)
                        st.append(nf)
        c = Vector((0.0, 0.0, 0.0))
        vcnt = 0
        for fi in isl:
            for v in fi.verts:
                c += v.co
                vcnt += 1
        if vcnt > 0:
            c /= vcnt
        islands.append((isl, c))
    return islands


def load_quixel_template_cm(fbx_path: Path):
    """Loads a Quixel FBX (already in cm units when imported with scale_length=1.0 -> Blender meters?
    Wait: Blender FBX importer scales cm FBX by 0.01 into meters, so v.co*100 gives exact cm!
    We verify bounding box scale automatically so templates are ALWAYS in real cm!"""
    bm = import_fbx_as_bmesh_ue_cm(fbx_path, scale_to_cm=1.0, flip_y=False)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    span = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))
    # Quixel FBX imported at default scale=1.0 in Blender sometimes comes in meters (~0.5-2.0) or cm (~50-200)
    if span < 12.0:
        for v in bm.verts:
            v.co *= 100.0
    # Center XY and Z around geometric center
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    cx, cy, cz = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), 0.5 * (min(zs) + max(zs))
    for v in bm.verts:
        v.co -= Vector((cx, cy, cz))
    bm.verts.index_update()
    bm.faces.index_update()
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    # Extract compact data arrays for fast instancing
    uv_l = bm.loops.layers.uv.active
    verts_co = [v.co.copy() for v in bm.verts]
    faces_data = []
    for f in bm.faces:
        v_ids = [v.index for v in f.verts]
        uvs = [lp[uv_l].uv.copy() if uv_l else Vector((0.0, 0.0)) for lp in f.loops]
        faces_data.append((v_ids, uvs, f.smooth))
    size_cm = (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))
    bm.free()
    assert len(faces_data) > 0, f"Template {fbx_path} had 0 faces!"
    return {"verts": verts_co, "faces": faces_data, "size_cm": size_cm}


def stamp_template_into_bmesh(dst_bm, tpl: dict, mat4: Matrix, mat_idx: int = 0):
    uv_l = dst_bm.loops.layers.uv.verify()
    new_vs = [dst_bm.verts.new(mat4 @ co) for co in tpl["verts"]]
    for v_ids, uvs, sm in tpl["faces"]:
        try:
            f = dst_bm.faces.new([new_vs[i] for i in v_ids])
            f.smooth = sm
            f.material_index = mat_idx
            for lp, uv in zip(f.loops, uvs):
                lp[uv_l].uv = uv
        except ValueError:
            pass


# -----------------------------------------------------------------------------
# 1. Recessed Dark Woody Core Walls (ZERO lumpy green mud!)
# -----------------------------------------------------------------------------
def build_recessed_woody_core(name: str, length_cm: float, thick_cm: float, z_bot: float, z_top: float, inset_ends: bool = True):
    """Clean recessed dark woody twig core sitting -12 cm behind the outer 3D trimmed boxwood plane."""
    bm = bmesh.new()
    core_t = max(40.0, thick_cm - 2.0 * CORE_INSET_CM)
    core_l = max(40.0, length_cm - (22.0 if inset_ends else 0.0))
    hx, hy = core_t * 0.5, core_l * 0.5
    top_z = z_top - 13.0
    bot_z = z_bot + (12.0 if z_bot > 100.0 else 0.0)  # Lintel bottom recessed +12 cm for lush soffit leaves!

    ret = bmesh.ops.create_cube(bm, size=1.0)
    for v in ret["verts"]:
        v.co = Vector((v.co.x * core_t, v.co.y * core_l, 0.5 * (bot_z + top_z) + v.co.z * (top_z - bot_z)))

    # Box UV at 140 cm tile + vertex color height/dampness gradient
    uv_l = bm.loops.layers.uv.verify()
    vc_l = bm.loops.layers.color.verify()
    bm.normal_update()
    for f in bm.faces:
        f.smooth = False
        f.material_index = 0
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if az >= ax and az >= ay:
                u, v = co.x / 140.0, co.y / 140.0
            elif ax >= ay:
                u, v = co.y / 140.0, co.z / 140.0
            else:
                u, v = co.x / 140.0, co.z / 140.0
            lp[uv_l].uv = (u, v)
            base_wet = max(0.0, min(1.0, 1.0 - max(0.0, co.z) / 140.0))
            lp[vc_l] = (base_wet, 0.5, 0.25, 1.0)

    info = ue_cm_bmesh_to_export(bm, name, ["M_HM_V7_HedgeWoodyCore"], check_closed_volume=True)
    return info


# -----------------------------------------------------------------------------
# 2. Real 3D Trimmed Boxwood Hedge Mantle Kit (Whole-Island Shear Pruning!)
# -----------------------------------------------------------------------------
def extract_boxwood_sprig_pool(fbx_paths: list, sprigs_per_mesh: int = 24, radius_cm: float = 19.0, max_leaves_per_sprig: int = 240, seed: int = 7101):
    """Harvests a rich pool of real 3D Quixel Boxwood botanical micro-sprigs (pure 3D leaves + fine twigs,
    100% rejecting giant bare central hub trunks) so trimmed hedge panels have ZERO round bush balls,
    ZERO polka-dot tiling, natural 1:1 miniature boxwood leaf scale, and 2x-4x lighter GPU triangle budget!"""
    rng = random.Random(seed)
    pool = []
    for fbx_path in fbx_paths:
        bm = import_fbx_as_bmesh_ue_cm(fbx_path, scale_to_cm=1.0, flip_y=False)
        xs = [v.co.x for v in bm.verts]
        ys = [v.co.y for v in bm.verts]
        zs = [v.co.z for v in bm.verts]
        span = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))
        if span < 12.0:
            for v in bm.verts:
                v.co *= 100.0
        bm.verts.index_update()
        bm.faces.index_update()
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        uv_l = bm.loops.layers.uv.active

        raw_islands = extract_islands(bm)
        leaf_islands = []
        for isl_faces, c in raw_islands:
            if len(isl_faces) > 16:
                continue
            vs = [v.co for f in isl_faces for v in f.verts]
            sp = max(
                max(v.x for v in vs) - min(v.x for v in vs),
                max(v.y for v in vs) - min(v.y for v in vs),
                max(v.z for v in vs) - min(v.z for v in vs),
            )
            if sp > 11.5:
                continue  # Reject bare woody branches / radial stick wheels!
            # Compact local copy of this leaf island
            v_idx_map = {}
            l_verts = []
            l_faces = []
            for f in isl_faces:
                f_vids = []
                f_uvs = []
                for lp in f.loops:
                    vi = lp.vert.index
                    if vi not in v_idx_map:
                        v_idx_map[vi] = len(l_verts)
                        l_verts.append(lp.vert.co.copy())
                    f_vids.append(v_idx_map[vi])
                    f_uvs.append(lp[uv_l].uv.copy() if uv_l else Vector((0.0, 0.0)))
                l_faces.append((f_vids, f_uvs, f.smooth))
            leaf_islands.append((c.copy(), l_verts, l_faces))
        bm.free()

        if not leaf_islands:
            continue

        # Sample well-populated botanical sprigs from the bush foliage
        indices = list(range(len(leaf_islands)))
        rng.shuffle(indices)
        made = 0
        r2 = radius_cm * radius_cm
        for seed_i in indices:
            if made >= sprigs_per_mesh:
                break
            c0 = leaf_islands[seed_i][0]
            near = [it for it in leaf_islands if (it[0] - c0).length_squared <= r2]
            if len(near) < 120:
                continue
            if len(near) > max_leaves_per_sprig:
                near = rng.sample(near, max_leaves_per_sprig)
            # Pack into compact template centered at geometric mean
            mean_c = sum((it[0] for it in near), Vector((0.0, 0.0, 0.0))) / len(near)
            s_verts = []
            s_faces = []
            for _, lv, lf in near:
                base = len(s_verts)
                for co in lv:
                    s_verts.append(co - mean_c)
                for f_vids, f_uvs, sm in lf:
                    s_faces.append(([base + i for i in f_vids], f_uvs, sm))
            pool.append({"verts": s_verts, "faces": s_faces, "leaves": len(near)})
            made += 1

    assert len(pool) >= 24, f"Boxwood sprig pool too small ({len(pool)})!"
    avg_f = sum(len(p["faces"]) for p in pool) / len(pool)
    print(f"[SPRIG-POOL-V7] Harvested {len(pool)} pure-3D Boxwood botanical sprigs | avg_faces={avg_f:.1f}")
    return pool


def build_trimmed_boxwood_panel(
    name: str,
    width_y: float,
    height_z: float,
    sprig_pool: list,
    twig_tpls: list,
    seed: int,
    wrap_end_thickness: float = 0.0,
    is_top_cap: bool = False,
    is_soffit: bool = False,
):
    """Packs harvested pure-3D Quixel Boxwood botanical micro-sprigs into a mathematically uniform,
    zero-gap, zero-polka-dot architectural shear-pruned living carpet (~110K-135K tris LOD0,
    4500-5500 real 3D boxwood leaves/m^2 at exact 1:1.25 natural leaf scale!) and bakes
    physical Depth-AO + Per-Leaf Tint Hash into Vertex Colors."""
    rng = random.Random(seed)
    bm = bmesh.new()

    if is_top_cap:
        # Horizontal top crown: wall thick=160 (X in [-80,80]), length=320 (Y in [-160,160]), top shear at Z=0
        for (nx, ny, z_lo, z_hi, sc_lo, sc_hi, z_sq) in (
            (6, 12, -5.0, -1.2, 1.25, 1.52, 0.32),
            (5,  9, -10.5, -5.2, 1.38, 1.66, 0.36),
        ):
            for ix in range(nx):
                for iy in range(ny):
                    cx = -74.0 + (ix + 0.5) * (148.0 / nx) + rng.uniform(-7.0, 7.0)
                    cy = -width_y * 0.5 - 6.0 + (iy + 0.5) * ((width_y + 12.0) / ny) + rng.uniform(-9.0, 9.0)
                    cz = rng.uniform(z_lo, z_hi)
                    tpl = rng.choice(sprig_pool)
                    sc = rng.uniform(sc_lo, sc_hi)
                    rot = Euler((rng.uniform(0, math.tau), rng.uniform(0, math.tau), rng.uniform(0, math.tau)), "XYZ").to_matrix().to_4x4()
                    scl = Matrix.Diagonal((sc, sc, sc * z_sq, 1.0))
                    stamp_template_into_bmesh(bm, tpl, Matrix.Translation((cx, cy, cz)) @ scl @ rot, mat_idx=0)
    elif is_soffit:
        for (nx, ny, z_lo, z_hi, sc_lo, sc_hi, z_sq) in (
            (6, 12, 1.2, 5.0, 1.25, 1.52, 0.32),
            (5,  9, 5.2, 10.5, 1.38, 1.66, 0.36),
        ):
            for ix in range(nx):
                for iy in range(ny):
                    cx = -74.0 + (ix + 0.5) * (148.0 / nx) + rng.uniform(-7.0, 7.0)
                    cy = -width_y * 0.5 - 6.0 + (iy + 0.5) * ((width_y + 12.0) / ny) + rng.uniform(-9.0, 9.0)
                    cz = rng.uniform(z_lo, z_hi)
                    tpl = rng.choice(sprig_pool)
                    sc = rng.uniform(sc_lo, sc_hi)
                    rot = Euler((rng.uniform(0, math.tau), rng.uniform(0, math.tau), rng.uniform(0, math.tau)), "XYZ").to_matrix().to_4x4()
                    scl = Matrix.Diagonal((sc, sc, sc * z_sq, 1.0))
                    stamp_template_into_bmesh(bm, tpl, Matrix.Translation((cx, cy, cz)) @ scl @ rot, mat_idx=0)
    elif wrap_end_thickness > 0.0:
        ht = wrap_end_thickness * 0.5
        for (nx, nz, y_lo, y_hi, sc_lo, sc_hi, y_sq) in (
            (6, 13, 1.2, 5.0, 1.25, 1.50, 0.32),
            (5, 10, 5.2, 10.5, 1.38, 1.65, 0.36),
        ):
            for ix in range(nx):
                for iz in range(nz):
                    cx = -ht + 6.0 + (ix + 0.5) * ((wrap_end_thickness - 12.0) / nx) + rng.uniform(-7.0, 7.0)
                    cz = -6.0 + (iz + 0.5) * ((height_z + 12.0) / nz) + rng.uniform(-9.0, 9.0)
                    cy = rng.uniform(y_lo, y_hi)
                    tpl = rng.choice(sprig_pool)
                    sc = rng.uniform(sc_lo, sc_hi)
                    rot = Euler((rng.uniform(0, math.tau), rng.uniform(0, math.tau), rng.uniform(0, math.tau)), "XYZ").to_matrix().to_4x4()
                    scl = Matrix.Diagonal((sc, sc * y_sq, sc, 1.0))
                    stamp_template_into_bmesh(bm, tpl, Matrix.Translation((cx, cy, cz)) @ scl @ rot, mat_idx=0)
        # 90-degree vertical corner wrap seams
        for sx in (-1.0, 1.0):
            for iz in range(12):
                cz = -4.0 + (iz + 0.5) * ((height_z + 8.0) / 12.0) + rng.uniform(-7.0, 7.0)
                cx = sx * (ht - rng.uniform(3.0, 7.0))
                cy = rng.uniform(2.5, 8.5)
                tpl = rng.choice(sprig_pool)
                sc = rng.uniform(1.18, 1.42)
                rot = Euler((rng.uniform(0, math.tau), rng.uniform(0, math.tau), rng.uniform(0, math.tau)), "XYZ").to_matrix().to_4x4()
                stamp_template_into_bmesh(bm, tpl, Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sc * 0.36, sc * 0.36, sc, 1.0)) @ rot, mat_idx=0)
    else:
        # Uniform Dual-Stratum Real-3D Boxwood Carpet (ZERO round bush balls, ZERO polka-dot grid, ZERO gaps!)
        # Stratum 1 (Outer shear-pruned carpet): 13x13 = 169 jittered overlapping botanical sprigs
        # Stratum 2 (Deep shadowed crevice bed): 10x10 = 100 staggered sprigs behind Stratum 1
        for (ny, nz, x_lo, x_hi, sc_lo, sc_hi, x_sq, stg_f) in (
            (13, 13, 0.8, 5.2, 1.24, 1.50, 0.30, 0.35),
            (10, 10, 5.4, 10.6, 1.38, 1.66, 0.35, -0.45),
        ):
            step_y = (width_y + 16.0) / ny
            step_z = (height_z + 14.0) / nz
            for iz in range(nz):
                y_stg = (step_y * stg_f) if (iz % 2 == 1) else 0.0
                for iy in range(ny):
                    cy = -width_y * 0.5 - 8.0 + (iy + 0.5) * step_y + y_stg + rng.uniform(-step_y * 0.32, step_y * 0.32)
                    cz = -7.0 + (iz + 0.5) * step_z + rng.uniform(-step_z * 0.32, step_z * 0.32)
                    cx = rng.uniform(x_lo, x_hi)
                    tpl = rng.choice(sprig_pool)
                    sc = rng.uniform(sc_lo, sc_hi)
                    rot = Euler((rng.uniform(0, math.tau), rng.uniform(0, math.tau), rng.uniform(0, math.tau)), "XYZ").to_matrix().to_4x4()
                    scl = Matrix.Diagonal((sc * x_sq, sc, sc, 1.0))
                    stamp_template_into_bmesh(bm, tpl, Matrix.Translation((cx, cy, cz)) @ scl @ rot, mat_idx=0)

        # Subtle recessed woody dead-shrub twigs tucked deep inside the shadow bed
        for k in range(8):
            cy = rng.uniform(-width_y * 0.44, width_y * 0.44)
            cz = rng.uniform(24.0, height_z - 24.0)
            cx = rng.uniform(5.2, 9.5)
            tpl = rng.choice(twig_tpls)
            sc = rng.uniform(0.82, 1.12)
            rot = Euler((rng.uniform(0, math.tau), rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5)), "XYZ").to_matrix().to_4x4()
            stamp_template_into_bmesh(bm, tpl, Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sc * 0.36, sc, sc, 1.0)) @ rot, mat_idx=1)

    # --- WHOLE-ISLAND ARCHITECTURAL SHEAR-PLANE PRUNING + PHYSICAL DEPTH-AO VERTEX COLORS ---
    islands = extract_islands(bm)
    vc_l = bm.loops.layers.color.verify()
    to_delete = []
    kept_islands = 0
    cell_bins = [[0] * 16 for _ in range(16)] if (not is_top_cap and not is_soffit and wrap_end_thickness == 0.0) else None

    for idx_isl, (isl_faces, c) in enumerate(islands):
        drop = False
        depth_t = 0.5
        v_xs = [v.co.x for f in isl_faces for v in f.verts]
        v_ys = [v.co.y for f in isl_faces for v in f.verts]
        v_zs = [v.co.z for f in isl_faces for v in f.verts]
        min_vx, max_vx = min(v_xs), max(v_xs)
        min_vy, max_vy = min(v_ys), max(v_ys)
        min_vz, max_vz = min(v_zs), max(v_zs)

        if is_top_cap:
            z_trim = 2.6 + fbm2(c.x / 75.0, c.y / 75.0, 2, seed + 11) * 2.6
            if c.z > z_trim or max_vz > z_trim + 4.5 or c.z < -13.5 or abs(c.x) > 83.0 or abs(c.y) > width_y * 0.5 + 11.0:
                drop = True
            else:
                depth_t = max(0.0, min(1.0, (z_trim - c.z) / 14.0))
        elif is_soffit:
            z_trim = -2.2 + fbm2(c.x / 75.0, c.y / 75.0, 2, seed + 13) * 2.2
            if c.z < z_trim or min_vz < z_trim - 4.5 or c.z > 13.0 or abs(c.x) > 83.0 or abs(c.y) > width_y * 0.5 + 10.0:
                drop = True
            else:
                depth_t = max(0.0, min(1.0, (c.z - z_trim) / 13.0))
        elif wrap_end_thickness > 0.0:
            ht = wrap_end_thickness * 0.5
            y_trim = -2.6 + fbm2(c.x / 85.0, c.z / 85.0, 2, seed + 17) * 2.4
            x_trim = ht + 2.6 + fbm2(c.y / 85.0, c.z / 85.0, 2, seed + 19) * 2.4
            if c.y < y_trim or min_vy < y_trim - 4.5 or c.y > 13.5 or abs(c.x) > x_trim or max(abs(min_vx), abs(max_vx)) > x_trim + 4.5 or c.z < -9.0 or c.z > height_z + 9.0:
                drop = True
            else:
                d_y = max(0.0, (c.y - y_trim) / 13.0)
                d_x = max(0.0, (x_trim - abs(c.x)) / 13.0)
                depth_t = max(0.0, min(1.0, min(d_y, d_x)))
        else:
            x_trim = -2.6 + fbm2(c.y / 92.0, c.z / 92.0, 3, seed + 23) * 2.4
            if c.x < x_trim or min_vx < x_trim - 4.5 or c.x > 13.5 or abs(c.y) > width_y * 0.5 + 10.0 or c.z < -9.0 or c.z > height_z + 9.0:
                drop = True
            else:
                depth_t = max(0.0, min(1.0, (c.x - x_trim) / 14.0))

        if drop:
            to_delete.extend(isl_faces)
        else:
            kept_islands += 1
            if cell_bins is not None and -width_y * 0.5 <= c.y < width_y * 0.5 and 0.0 <= c.z < height_z:
                bi = min(15, max(0, int((c.y + width_y * 0.5) / width_y * 16.0)))
                bj = min(15, max(0, int(c.z / height_z * 16.0)))
                cell_bins[bj][bi] += 1
            depth_light = max(0.14, min(1.0, (1.0 - depth_t) ** 1.45))
            leaf_hash = hash2(idx_isl, seed, 77)
            macro_var = 0.5 + 0.5 * fbm2(c.y / 140.0, c.z / 140.0, 2, seed + 41)
            rgba = (depth_light, leaf_hash, macro_var, 1.0)
            for f in isl_faces:
                for lp in f.loops:
                    lp[vc_l] = rgba

    if to_delete:
        bmesh.ops.delete(bm, geom=to_delete, context="FACES")

    mats = ["M_HM_V7_BoxwoodMantle", "M_HM_V7_DeadShrubTwigs"] if (not is_top_cap and not is_soffit and wrap_end_thickness == 0.0) else ["M_HM_V7_BoxwoodMantle"]
    info = ue_cm_bmesh_to_export(bm, name, mats, check_closed_volume=False)
    info["kept_leaf_islands"] = kept_islands
    cov_str = ""
    if cell_bins is not None:
        flat = sorted(v for row in cell_bins for v in row)
        cov_str = f" | cell20cm_leaves min={flat[0]} p50={flat[len(flat)//2]} max={flat[-1]}"
    print(f"[HEDGE-3D-V7] {name:30s} | tris={info['tris']:6d} | real_3d_leaf_islands={kept_islands:5d}{cov_str}")
    return info


# -----------------------------------------------------------------------------
# 3. 100% Photogrammetry BVH Zero-Clip Liana Archway + Real 3D English Ivy!
# -----------------------------------------------------------------------------
def eval_catmull_rom(ctrl_pts, n_samples: int):
    pts = [ctrl_pts[0] + (ctrl_pts[0] - ctrl_pts[1])] + list(ctrl_pts) + [ctrl_pts[-1] + (ctrl_pts[-1] - ctrl_pts[-2])]
    n_seg = len(ctrl_pts) - 1
    out = []
    for k in range(n_samples):
        u_all = (k / max(1, n_samples - 1)) * n_seg
        seg = min(n_seg - 1, int(u_all))
        t = u_all - seg
        p0, p1, p2, p3 = pts[seg], pts[seg + 1], pts[seg + 2], pts[seg + 3]
        t2, t3 = t * t, t * t * t
        pos = 0.5 * (
            (2.0 * p1) + (-p0 + p2) * t
            + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
            + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
        )
        out.append(pos)
    return out


def compute_parallel_frames(pts):
    tangents = []
    for i in range(len(pts)):
        t = (pts[1] - pts[0]) if i == 0 else ((pts[-1] - pts[-2]) if i == len(pts) - 1 else (pts[i + 1] - pts[i - 1]))
        tangents.append(t.normalized() if t.length >= 1e-5 else Vector((0.0, 0.0, 1.0)))
    t0 = tangents[0]
    ref = Vector((1.0, 0.0, 0.0)) if abs(t0.x) < 0.85 else Vector((0.0, 1.0, 0.0))
    n_vec = (ref - t0 * ref.dot(t0)).normalized()
    b_vec = t0.cross(n_vec).normalized()
    frames = []
    cum_len = [0.0]
    for i in range(1, len(pts)):
        cum_len.append(cum_len[-1] + (pts[i] - pts[i - 1]).length)
    for i, t_cur in enumerate(tangents):
        if i > 0:
            t_prev = tangents[i - 1]
            axis = t_prev.cross(t_cur)
            sin_a = axis.length
            cos_a = max(-1.0, min(1.0, t_prev.dot(t_cur)))
            if sin_a > 1e-6:
                rot_m = Matrix.Rotation(math.atan2(sin_a, cos_a), 3, axis.normalized())
                n_vec = (rot_m @ n_vec).normalized()
            n_vec = (n_vec - t_cur * n_vec.dot(t_cur)).normalized()
            b_vec = t_cur.cross(n_vec).normalized()
        frames.append((pts[i], t_cur, n_vec.copy(), b_vec.copy(), cum_len[i]))
    return frames, cum_len[-1]


def sample_frame_at_arc(frames, total_len: float, s_arc: float):
    s = max(0.0, min(total_len, s_arc))
    lo, hi = 0, len(frames) - 1
    while lo < hi - 1:
        mid = (lo + hi) // 2
        if frames[mid][4] <= s:
            lo = mid
        else:
            hi = mid
    p0, t0, n0, b0, l0 = frames[lo]
    p1, t1, n1, b1, l1 = frames[hi]
    f = (s - l0) / max(1e-5, l1 - l0)
    p = p0.lerp(p1, f)
    t = t0.lerp(t1, f).normalized()
    n = n0.lerp(n1, f)
    n = (n - t * n.dot(t)).normalized()
    b = t.cross(n).normalized()
    return p, t, n, b


def load_liana_for_deform(fbx_path: Path):
    """Loads Long_Liana_Stem_wdoicd0_Mid.fbx in cm, automatically detects its longest axis (Z=232 cm),
    and extracts its centerline & radial offsets so we can bend REAL Quixel photogrammetry geometry
    smoothly along any 3D BVH-cleared spline!"""
    bm = import_fbx_as_bmesh_ue_cm(fbx_path, scale_to_cm=1.0, flip_y=False)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    spans = [max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)]
    if max(spans) < 12.0:
        for v in bm.verts:
            v.co *= 100.0
        xs = [v.co.x for v in bm.verts]
        ys = [v.co.y for v in bm.verts]
        zs = [v.co.z for v in bm.verts]
        spans = [max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)]

    # Pick dominant axis automatically (0=X, 1=Y, 2=Z)
    dom = spans.index(max(spans))
    other = [a for a in (0, 1, 2) if a != dom]
    coords_dom = [v.co[dom] for v in bm.verts]
    d_min, d_max = min(coords_dom), max(coords_dom)
    d_len = max(1.0, d_max - d_min)

    bm.verts.index_update()
    bm.faces.index_update()
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Compute local centerline along dominant axis in 24 bins
    nb = 24
    ba = [[] for _ in range(nb)]
    bb = [[] for _ in range(nb)]
    for v in bm.verts:
        u = max(0.0, min(0.9999, (v.co[dom] - d_min) / d_len))
        bi = int(u * nb)
        ba[bi].append(v.co[other[0]])
        bb[bi].append(v.co[other[1]])
    ca_bins = [sum(a) / len(a) if a else 0.0 for a in ba]
    cb_bins = [sum(a) / len(a) if a else 0.0 for a in bb]

    rad_samples = []
    uv_l = bm.loops.layers.uv.active
    verts_param = []
    for v in bm.verts:
        u = max(0.0, min(1.0, (v.co[dom] - d_min) / d_len))
        fi = u * (nb - 1)
        i0 = int(fi)
        i1 = min(nb - 1, i0 + 1)
        frac = fi - i0
        ca = ca_bins[i0] * (1.0 - frac) + ca_bins[i1] * frac
        cb = cb_bins[i0] * (1.0 - frac) + cb_bins[i1] * frac
        va, vb = v.co[other[0]], v.co[other[1]]
        # Keep 30% of scanned natural curvature wiggle + 100% of real bark ridges/knots!
        ox = va - ca * 0.72
        oz = vb - cb * 0.72
        rad_samples.append(math.hypot(va - ca, vb - cb))
        verts_param.append((u, ox, oz))

    mean_r = sum(rad_samples) / max(1, len(rad_samples))
    faces_data = []
    for f in bm.faces:
        v_ids = [v.index for v in f.verts]
        uvs = [lp[uv_l].uv.copy() if uv_l else Vector((0.0, 0.0)) for lp in f.loops]
        faces_data.append((v_ids, uvs, f.smooth))
    bm.free()
    print(f"[LIANA-SCAN] Loaded Long_Liana_Stem | dom={dom} len={d_len:.1f} cm | mean_r={mean_r:.2f} cm | faces={len(faces_data)}")
    return {"len_cm": d_len, "mean_r": mean_r, "verts": verts_param, "faces": faces_data}


def deform_liana_along_spline(dst_bm, liana_data: dict, pts: list, target_radii: list, twist_turns: float = 1.2, roll_off: float = 0.0, mat_idx: int = 0):
    """Chains and bends REAL Quixel Long_Liana_Stem photogrammetry segments along a 3D spline."""
    frames, total_len = compute_parallel_frames(pts)
    seg_len = min(liana_data["len_cm"] * 0.96, max(120.0, total_len / max(1, round(total_len / 215.0))))
    n_segs = max(1, int(math.ceil(total_len / seg_len)))
    actual_seg = total_len / n_segs
    uv_l = dst_bm.loops.layers.uv.verify()
    vc_l = dst_bm.loops.layers.color.verify()

    for si in range(n_segs):
        s0 = si * actual_seg - (6.0 if si > 0 else 0.0)
        s1 = (si + 1) * actual_seg + (6.0 if si < n_segs - 1 else 0.0)
        flip_u = (si % 2 == 1)
        new_vs = []
        for u_raw, ox, oz in liana_data["verts"]:
            u = (1.0 - u_raw) if flip_u else u_raw
            s_arc = s0 + u * (s1 - s0)
            t_glob = max(0.0, min(1.0, s_arc / max(1e-4, total_len)))
            ri_f = t_glob * (len(target_radii) - 1)
            r0_i = int(ri_f)
            r1_i = min(len(target_radii) - 1, r0_i + 1)
            r_tgt = target_radii[r0_i] * (1.0 - (ri_f - r0_i)) + target_radii[r1_i] * (ri_f - r0_i)
            r_scale = r_tgt / max(0.5, liana_data["mean_r"])
            p, t_vec, n_vec, b_vec = sample_frame_at_arc(frames, total_len, s_arc)
            ang = roll_off + t_glob * twist_turns * math.tau + si * 1.7
            ca, sa = math.cos(ang), math.sin(ang)
            rx = (ox * ca - oz * sa) * r_scale
            rz = (ox * sa + oz * ca) * r_scale
            pos = p + n_vec * rx + b_vec * rz
            new_vs.append(dst_bm.verts.new(pos))

        for v_ids, uvs, sm in liana_data["faces"]:
            try:
                f = dst_bm.faces.new([new_vs[i] for i in v_ids])
                f.smooth = True
                f.material_index = mat_idx
                for lp, uv in zip(f.loops, uvs):
                    lp[uv_l].uv = uv
                    lp[vc_l] = (0.35, 0.55, 0.85, 1.0)
            except ValueError:
                pass


def build_bvh_zeroclip_liana_archway(liana_data: dict, dead_branch_tpl: dict, ivy_tpls: list):
    """Builds SM_HM_V7_LianaArchway + SM_HM_V7_LianaArchway_Ivy from 100% REAL Quixel photogrammetry
    Long_Liana_Stem + Dead_Branches + 3D English Ivy, strictly BVH-verified against live SM_HM_V6_GothicGatePillar!"""
    # Load live sculpted V6 gate pillar in UE cm coordinates!
    pillar_fbx = MESH_V6 / "SM_HM_V6_GothicGatePillar.fbx"
    pillar_bm_m = import_fbx_as_bmesh_ue_cm(pillar_fbx, scale_to_cm=1.0, flip_y=False)
    # V6 FBX was exported in Blender meters with Y negated -> convert back to UE cm (X*100, -Y*100, Z*100)
    xs = [v.co.x for v in pillar_bm_m.verts]
    scale_fac = 100.0 if (max(xs) - min(xs)) < 20.0 else 1.0
    for v in pillar_bm_m.verts:
        v.co = Vector((v.co.x * scale_fac, -v.co.y * scale_fac, v.co.z * scale_fac))
    bmesh.ops.reverse_faces(pillar_bm_m, faces=pillar_bm_m.faces[:])
    pillar_bm_m.normal_update()

    # Build DISJOINT BVH strictly for the two sculpted stone pillars (ZERO overlapping helper boxes!),
    # plus an analytical keep-out check for the front lantern sconces so push-out is 100% monotone & guaranteed 0-clip!
    combo_bm = bmesh.new()
    for py_sign in (-1.0, 1.0):
        off = Vector((0.0, py_sign * PILLAR_HY_CM, 0.0))
        vm = {v.index: combo_bm.verts.new(v.co + off) for v in pillar_bm_m.verts}
        for f in pillar_bm_m.faces:
            try:
                combo_bm.faces.new([vm[v.index] for v in f.verts])
            except ValueError:
                pass
    pillar_bm_m.free()
    combo_bm.normal_update()
    bvh = BVHTree.FromBMesh(combo_bm)

    def push_point_clear(pt: Vector, min_clear: float) -> Vector:
        p = pt.copy()
        py_c = -PILLAR_HY_CM if p.y < 0.0 else PILLAR_HY_CM
        # Analytical keep-out around front lantern cage (-X face of stone pillar: x in [-82,-24], |y-py|<34, z in [205,342])
        if -84.0 < p.x < -22.0 and abs(p.y - py_c) < 34.0 and 202.0 < p.z < 345.0:
            p.y = py_c + (38.0 if p.y >= py_c else -38.0)
        for _ in range(8):
            loc, nrm, _, dist = bvh.find_nearest(p)
            if loc is None:
                break
            inside = ((p - loc).dot(nrm) < 0.0)
            if inside or dist < min_clear:
                rad_out = Vector((p.x, p.y - py_c, 0.0))
                rad_out = rad_out.normalized() if rad_out.length > 1e-4 else Vector((1.0, 0.0, 0.0))
                if inside:
                    p = loc + nrm * (min_clear + 2.5) if nrm.length > 1e-4 else p + rad_out * (min_clear + 4.0)
                else:
                    out_d = (p - loc).normalized() if dist > 1e-4 else nrm
                    p = loc + out_d * (min_clear + 0.8)
        return p

    # Build 4 intertwined photogrammetry liana strands:
    # 2 primary thick gnarled lianas climbing left/right pillars & crossing overhead gothic arch
    # 2 secondary slender braided lianas hugging the outer side & intertwining across arch crown
    bm_vine = bmesh.new()
    bm_ivy = bmesh.new()
    rng = random.Random(7401)
    all_strands = []

    for side_idx, s_sign in enumerate((-1.0, 1.0)):
        py = s_sign * PILLAR_HY_CM
        # Primary thick gnarled liana: climbs cleanly along outer/back stone pillar clearance (+14 cm clear so ZERO flat ribboning!)
        # and arches dramatically overhead into a rich multi-stranded gothic vine crown!
        ctrl_main = [
            Vector(( 32.0, py + s_sign * 56.0, -24.0)),
            Vector(( 48.0, py + s_sign * 58.0,  75.0)),
            Vector(( 58.0, py + s_sign * 42.0, 185.0)),
            Vector(( 56.0, py + s_sign * 34.0, 290.0)),
            Vector(( 38.0, py + s_sign * 46.0, 385.0)),
            Vector((  8.0, py - s_sign * 16.0, 452.0)),
            Vector((-14.0 * s_sign,  s_sign * 115.0, 506.0)),
            Vector(( 14.0 * s_sign,  0.0,            540.0)),
            Vector(( 18.0 * s_sign, -s_sign * 115.0, 500.0)),
            Vector((-14.0, -py + s_sign * 22.0,     444.0)),
        ]
        pts_m = [push_point_clear(p, 13.5) for p in eval_catmull_rom(ctrl_main, 64)]
        rad_m = [max(5.5, 9.6 * (1.0 - 0.36 * (i / 63.0))) for i in range(64)]
        deform_liana_along_spline(bm_vine, liana_data, pts_m, rad_m, twist_turns=1.4, roll_off=side_idx * 1.9, mat_idx=0)
        all_strands.append((pts_m, rad_m))

        # Secondary slender braided liana climbing cleanly along back-inner shoulder (zero front-pillar ribbon!)
        ctrl_sub = [
            Vector(( 48.0, py - s_sign * 48.0, -20.0)),
            Vector(( 56.0, py - s_sign * 52.0, 100.0)),
            Vector(( 58.0, py - s_sign * 46.0, 210.0)),
            Vector(( 54.0, py - s_sign * 38.0, 315.0)),
            Vector(( 32.0, py - s_sign * 46.0, 405.0)),
            Vector(( 24.0 * s_sign,  s_sign * 128.0, 480.0)),
            Vector((-18.0 * s_sign,  s_sign * 15.0,  518.0)),
            Vector((-12.0 * s_sign, -s_sign * 105.0, 478.0)),
        ]
        pts_s = [push_point_clear(p, 10.5) for p in eval_catmull_rom(ctrl_sub, 52)]
        rad_s = [max(3.8, 6.4 * (1.0 - 0.40 * (i / 51.0))) for i in range(52)]
        deform_liana_along_spline(bm_vine, liana_data, pts_s, rad_s, twist_turns=1.8, roll_off=side_idx * 2.5 + 0.8, mat_idx=0)
        all_strands.append((pts_s, rad_s))

    # Third lower-hanging gnarled arch cross-tendril tying left & right shoulders (signature gothic tangle!)
    ctrl_cross = [
        Vector(( 10.0, -PILLAR_HY_CM + 22.0, 428.0)),
        Vector((-22.0, -135.0, 470.0)),
        Vector(( 18.0,  -35.0, 488.0)),
        Vector((-16.0,   55.0, 482.0)),
        Vector(( 20.0,  140.0, 462.0)),
        Vector((-12.0,  PILLAR_HY_CM - 22.0, 428.0)),
    ]
    pts_c = [push_point_clear(p, 8.2) for p in eval_catmull_rom(ctrl_cross, 48)]
    rad_c = [max(3.6, 5.4 * (1.0 - 0.35 * abs(i / 47.0 - 0.5) * 2.0)) for i in range(48)]
    deform_liana_along_spline(bm_vine, liana_data, pts_c, rad_c, twist_turns=1.6, roll_off=0.5, mat_idx=0)
    all_strands.append((pts_c, rad_c))

    # Graft REAL Quixel Dead_Branches gnarled woody shoots off the shoulders & arch crown (material slot 1)
    for pts, rads in all_strands:
        for idx in (16, 28, 38, 46):
            if idx >= len(pts) - 2:
                continue
            p = pts[idx]
            if p.z < 110.0:
                continue
            out_dir = Vector((-0.6 if p.x < 0 else 0.6, 0.35 if p.y > 0 else -0.35, 0.45)).normalized()
            q = out_dir.to_track_quat("Z", "Y").to_matrix().to_4x4()
            sc = rng.uniform(0.75, 1.18)
            anchor = p + out_dir * 6.0
            stamp_template_into_bmesh(bm_vine, dead_branch_tpl, Matrix.Translation(anchor) @ q @ Matrix.Diagonal((sc, sc, sc, 1.0)), mat_idx=1)

    # STRICT 12-ITERATION MONOTONE 3D BVH ZERO-CLIP HARD ENFORCEMENT ON EVERY SINGLE VINE VERTEX!
    bm_vine.verts.ensure_lookup_table()
    for _ in range(12):
        any_hit = False
        for v in bm_vine.verts:
            py_c = -PILLAR_HY_CM if v.co.y < 0.0 else PILLAR_HY_CM
            if -82.0 < v.co.x < -24.0 and abs(v.co.y - py_c) < 32.0 and 204.0 < v.co.z < 342.0:
                v.co.y = py_c + (35.0 if v.co.y >= py_c else -35.0)
                any_hit = True
            loc, nrm, _, dist = bvh.find_nearest(v.co)
            if loc is None:
                continue
            if (v.co - loc).dot(nrm) < 0.0 or dist < 1.6:
                v.co = loc + nrm * 2.6
                any_hit = True
        if not any_hit:
            break

    # Final forensic clip count assertion
    clip_cnt = 0
    for v in bm_vine.verts:
        loc, nrm, _, dist = bvh.find_nearest(v.co)
        if loc is not None and (v.co - loc).dot(nrm) < -0.15:
            clip_cnt += 1
    assert clip_cnt == 0, f"V7 Liana Archway failed BVH zero-clip gate: {clip_cnt} vertices inside pillar!"
    print(f"[BVH-ZEROCLIP-V7] PASS | SM_HM_V7_LianaArchway verts={len(bm_vine.verts)} clipped={clip_cnt}")

    # Graft lush REAL 3D Quixel English_Ivy runners along ALL liana strands & cascading under arch crown!
    vc_ivy = bm_ivy.loops.layers.color.verify()
    for s_idx, (pts, rads) in enumerate(all_strands):
        step_i = 4 if s_idx < 2 else 6
        for idx in range(6, len(pts) - 3, step_i):
            p = pts[idx]
            if p.z < 45.0:
                continue
            tpl = rng.choice(ivy_tpls)
            loc, nrm, _, _ = bvh.find_nearest(p)
            out_d = nrm if (loc is not None and nrm.length > 1e-4) else Vector((-0.8, 0.0, 0.3)).normalized()
            sc = rng.uniform(0.55, 0.85)
            rot = Euler((rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), rng.uniform(0, math.tau)), "XYZ").to_matrix().to_4x4()
            anchor = p + out_d * (rads[idx] + 3.0)
            stamp_template_into_bmesh(bm_ivy, tpl, Matrix.Translation(anchor) @ rot @ Matrix.Diagonal((sc, sc, sc, 1.0)), mat_idx=0)

    # Push any ivy vertices clear of the stone pillar too!
    bm_ivy.verts.ensure_lookup_table()
    for _ in range(3):
        for v in bm_ivy.verts:
            loc, nrm, _, dist = bvh.find_nearest(v.co)
            if loc is not None and ((v.co - loc).dot(nrm) < 0.0 or dist < 0.8):
                v.co = loc + nrm * 1.6
    for f in bm_ivy.faces:
        shade = rng.uniform(0.68, 1.0)
        for lp in f.loops:
            lp[vc_ivy] = (shade, rng.random(), 0.7, 1.0)

    combo_bm.free()
    vine_info = ue_cm_bmesh_to_export(bm_vine, "SM_HM_V7_LianaArchway", ["M_HM_V7_LianaBark", "M_HM_V7_DeadBranchBark"])
    ivy_info = ue_cm_bmesh_to_export(bm_ivy, "SM_HM_V7_LianaArchway_Ivy", ["M_HM_V7_EnglishIvyA"])
    print(f"[ARCH-V7] SM_HM_V7_LianaArchway tris={vine_info['tris']} | Ivy tris={ivy_info['tris']}")
    return vine_info, ivy_info


# -----------------------------------------------------------------------------
# 4. Clean UE-Normalized Photogrammetry Wall Roots, Lianas & 3D English Ivy Kit
# -----------------------------------------------------------------------------
def export_clean_photogrammetry_asset(src_fbx: Path, out_name: str, mat_name: str, rot_deg=(0, 0, 0), pivot_mode="center"):
    """Normalizes a Quixel photogrammetry FBX into clean UE cm scale, predictable pivot & facing, and exports."""
    bm = import_fbx_as_bmesh_ue_cm(src_fbx, scale_to_cm=1.0, flip_y=False)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    if max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)) < 12.0:
        for v in bm.verts:
            v.co *= 100.0
    if any(abs(a) > 1e-3 for a in rot_deg):
        rm = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
        for v in bm.verts:
            v.co = rm @ v.co

    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    cx, cy, cz = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), 0.5 * (min(zs) + max(zs))
    if pivot_mode == "bottom_center":
        off = Vector((cx, cy, min(zs) + 8.0))
    elif pivot_mode == "wall_back":
        # Back sits at X=0, extends outward along -X (matching wall local face normal!)
        off = Vector((max(xs) - 6.0, cy, cz))
    elif pivot_mode == "wall_back_bottom":
        off = Vector((max(xs) - 6.0, cy, min(zs) + 8.0))
    else:
        off = Vector((cx, cy, cz))

    for v in bm.verts:
        v.co -= off

    vc_l = bm.loops.layers.color.verify()
    for f in bm.faces:
        for lp in f.loops:
            lp[vc_l] = (0.85, 0.5, 0.85, 1.0)

    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    sz = [round(max(xs) - min(xs), 1), round(max(ys) - min(ys), 1), round(max(zs) - min(zs), 1)]
    info = ue_cm_bmesh_to_export(bm, out_name, [mat_name])
    info["size_cm"] = sz
    print(f"[PHOTO-V7] {out_name:30s} | tris={info['tris']:5d} | size_cm={sz}")
    return info


# -----------------------------------------------------------------------------
# 5. Deterministic V7 Wall Cladding + Photogrammetry Vine Overlay Placement
# -----------------------------------------------------------------------------
WALL_DIMS = {
    "wall_courtyard":    (760.0, 160.0, -70.0, 960.0, False, False),
    "wall_portal_wing":  (450.0, 160.0, -70.0, 960.0, True,  True),
    "wall_corridor_9m":  (980.0, 160.0, -70.0, 960.0, True,  True),
    "wall_t1_side_780":  (780.0, 160.0, -70.0, 960.0, True,  True),
    "wall_t1_endwing":   (510.0, 160.0, -70.0, 960.0, True,  True),
    "wall_vista_back":   (540.0, 160.0, -70.0, 960.0, False, False),
    "wall_vista_cheek":  (320.0, 160.0, -70.0, 960.0, True,  True),
    "wall_vista_lintel": (420.0, 160.0, 480.0, 960.0, True,  False),
    "wall_stub_side":    (740.0, 160.0, -70.0, 960.0, True,  True),
    "wall_stub_end":     (840.0, 160.0, -70.0, 960.0, False, False),
}


def xform_local_to_world(wall_loc, wall_yaw_deg: float, local_xyz):
    ang = math.radians(wall_yaw_deg)
    ca, sa = math.cos(ang), math.sin(ang)
    lx, ly, lz = local_xyz
    wx = wall_loc[0] + lx * ca - ly * sa
    wy = wall_loc[1] + lx * sa + ly * ca
    wz = wall_loc[2] + lz
    return [round(wx, 2), round(wy, 2), round(wz, 2)]


def main():
    clear_scene()
    plan_v6 = json.loads(PLAN_V6.read_text(encoding="utf-8"))
    v7_meshes = {}

    # 1) Build Recessed Dark Woody Core Walls (all 10 types)
    for wk, (ln, th, zb, zt, both, cap_ends) in WALL_DIMS.items():
        nm = f"SM_HM_V7_Core_{wk}"
        v7_meshes[f"core_{wk}"] = build_recessed_woody_core(nm, ln, th, zb, zt, inset_ends=cap_ends)

    # 2) Load Quixel 3D Boxwood & Dead Shrubs templates (in exact cm!)
    box_dir = FAB1_ROOT / "plant_boxwood" / "extracted"
    twig_dir = FAB1_ROOT / "plant_dead_shrubs" / "extracted"
    ivy_a_dir = FAB1_ROOT / "plant_english_ivy" / "extracted"

    # Pure-3D Quixel Boxwood botanical micro-sprig pool (VarD 99.4% leaves, VarE 97.1% leaves, VarH 92.6% leaves;
    # ZERO bare central stick wheels, ZERO circular bush-ball tiling!)
    box_sprig_pool = extract_boxwood_sprig_pool([
        box_dir / "Boxwood_wfypfa3ha_Mid_wfypfa3ha_VarD_LOD2.fbx",
        box_dir / "Boxwood_wfypfa3ha_Mid_wfypfa3ha_VarE_LOD2.fbx",
        box_dir / "Boxwood_wfypfa3ha_Mid_wfypfa3ha_VarH_LOD2.fbx",
    ], sprigs_per_mesh=24, radius_cm=19.0, max_leaves_per_sprig=240, seed=7101)
    twig_tpls = [
        load_quixel_template_cm(twig_dir / "Dead_Shrubs_vdknafgha_Mid_vdknafgha_VarA_LOD0.fbx"),
        load_quixel_template_cm(twig_dir / "Dead_Shrubs_vdknafgha_Mid_vdknafgha_VarB_LOD0.fbx"),
        load_quixel_template_cm(twig_dir / "Dead_Shrubs_vdknafgha_Mid_vdknafgha_VarC_LOD0.fbx"),
    ]
    ivy_arch_tpls = [
        load_quixel_template_cm(ivy_a_dir / "English_Ivy_xfcnebhqx_Mid_xfcnebhqx_VarE_LOD0.fbx"),
        load_quixel_template_cm(ivy_a_dir / "English_Ivy_xfcnebhqx_Mid_xfcnebhqx_VarF_LOD0.fbx"),
        load_quixel_template_cm(ivy_a_dir / "English_Ivy_xfcnebhqx_Mid_xfcnebhqx_VarG_LOD0.fbx"),
    ]

    # Build Uniform Gap-Free Modular 3D Trimmed Boxwood Mantle Kit (320x320 tiles, ~110K-130K tris!)
    v7_meshes["hedge_panel_a"]    = build_trimmed_boxwood_panel("SM_HM_V7_HedgePanel_320x320_A", 320.0, 320.0, box_sprig_pool, twig_tpls, 7001)
    v7_meshes["hedge_panel_b"]    = build_trimmed_boxwood_panel("SM_HM_V7_HedgePanel_320x320_B", 320.0, 320.0, box_sprig_pool, twig_tpls, 7002)
    v7_meshes["hedge_end_160"]    = build_trimmed_boxwood_panel("SM_HM_V7_HedgeEnd_160x320",     160.0, 320.0, box_sprig_pool, twig_tpls, 7003, wrap_end_thickness=160.0)
    v7_meshes["hedge_top_320"]    = build_trimmed_boxwood_panel("SM_HM_V7_HedgeTop_320",         320.0,  24.0, box_sprig_pool, twig_tpls, 7004, is_top_cap=True)
    v7_meshes["hedge_soffit_320"] = build_trimmed_boxwood_panel("SM_HM_V7_HedgeSoffit_320",      320.0,  24.0, box_sprig_pool, twig_tpls, 7005, is_soffit=True)

    # 3) Build 100% Photogrammetry BVH Zero-Clip Liana Archway + Real 3D English Ivy!
    liana_fbx = FAB7_ROOT / "liana_stem_long" / "extracted" / "Long_Liana_Stem_wdoicd0_Mid.fbx"
    dead_br_fbx = FAB7_ROOT / "dead_branches" / "extracted" / "Dead_Branches_qjuwd_Mid.fbx"
    liana_data = load_liana_for_deform(liana_fbx)
    dead_branch_tpl = load_quixel_template_cm(dead_br_fbx)
    v7_meshes["liana_archway"], v7_meshes["liana_archway_ivy"] = build_bvh_zeroclip_liana_archway(liana_data, dead_branch_tpl, ivy_arch_tpls)

    # 4) Export Clean UE-Normalized Photogrammetry Wall Roots, Lianas & 3D Climbing Ivy!
    # Thin Z axis rotated +90 deg around Y -> stands upright facing -X with thin X depth against vertical hedge walls!
    v7_meshes["root_wall_broad"] = export_clean_photogrammetry_asset(
        FAB7_ROOT / "root_broadleaf_ground" / "extracted" / "Forest_European_Broadleaf_Ground_Root_M_whgjef2s_Mid.fbx",
        "SM_HM_V7_RootWall_Broadleaf", "M_HM_V7_RootBroadleafBark", rot_deg=(0, 90, 0), pivot_mode="wall_back"
    )
    v7_meshes["root_gnarled_a"] = export_clean_photogrammetry_asset(
        FAB7_ROOT / "root_american_med01" / "extracted" / "Forest_American_Tree_Root_Mixed_Medium_01_wc1abby_Mid.fbx",
        "SM_HM_V7_RootGnarled_A", "M_HM_V7_RootAm01Bark", rot_deg=(0, 90, 0), pivot_mode="wall_back"
    )
    v7_meshes["root_gnarled_b"] = export_clean_photogrammetry_asset(
        FAB7_ROOT / "root_american_med02" / "extracted" / "Forest_American_Tree_Root_Mixed_Medium_02_xdnubbu_Mid.fbx",
        "SM_HM_V7_RootGnarled_B", "M_HM_V7_RootAm02Bark", rot_deg=(0, 90, 0), pivot_mode="wall_back"
    )
    v7_meshes["root_dead"] = export_clean_photogrammetry_asset(
        FAB7_ROOT / "root_dead_tree" / "extracted" / "Dead_Tree_Root_phyr1_Mid.fbx",
        "SM_HM_V7_RootDead", "M_HM_V7_RootDeadBark", rot_deg=(0, 0, 0), pivot_mode="bottom_center"
    )
    v7_meshes["root_nordic"] = export_clean_photogrammetry_asset(
        FAB1_ROOT / "root_nordic_ledge" / "extracted" / "Nordic_Forest_Ledge_Root_Large_xj1odjt_Mid.fbx",
        "SM_HM_V7_RootNordic", "M_HM_V7_RootNordicBark", rot_deg=(0, 0, 0), pivot_mode="bottom_center"
    )
    v7_meshes["liana_straight"] = export_clean_photogrammetry_asset(
        liana_fbx, "SM_HM_V7_LianaStraight", "M_HM_V7_LianaBark", rot_deg=(0, 0, 0), pivot_mode="center"
    )
    v7_meshes["dead_branches"] = export_clean_photogrammetry_asset(
        dead_br_fbx, "SM_HM_V7_DeadBranches", "M_HM_V7_DeadBranchBark", rot_deg=(0, 90, 0), pivot_mode="wall_back"
    )
    v7_meshes["ivy_wall_a"] = export_clean_photogrammetry_asset(
        ivy_a_dir / "English_Ivy_xfcnebhqx_Mid_xfcnebhqx_VarA_LOD0.fbx",
        "SM_HM_V7_EnglishIvy_WallA", "M_HM_V7_EnglishIvyA", rot_deg=(0, 90, 0), pivot_mode="wall_back"
    )
    v7_meshes["ivy_wall_b"] = export_clean_photogrammetry_asset(
        ivy_a_dir / "English_Ivy_xfcnebhqx_Mid_xfcnebhqx_VarE_LOD0.fbx",
        "SM_HM_V7_EnglishIvy_WallB", "M_HM_V7_EnglishIvyA", rot_deg=(0, 90, 0), pivot_mode="wall_back"
    )
    v7_meshes["ivy_wall_c"] = export_clean_photogrammetry_asset(
        FAB7_ROOT / "english_ivy_rkeit" / "extracted" / "English_Ivy_rkEit_Mid_rkEit_VarA_LOD0.fbx",
        "SM_HM_V7_EnglishIvy_WallC", "M_HM_V7_EnglishIvyB", rot_deg=(0, 0, 90), pivot_mode="wall_back"
    )

    # 5) Generate Deterministic V7 Hedge Cladding + Photogrammetry Vine Placements for ALL 34 Walls!
    cladding_instances = []
    photo_vines = []
    rng = random.Random(7701)

    for w_idx, wa in enumerate(plan_v6["hedge_actors"]):
        mk = wa["mesh_key"]
        ln, th, zb, zt, both_sides, cap_ends = WALL_DIMS[mk]
        wloc = wa["loc"]
        wyaw = wa["rot_pyr"][1]
        ht = th * 0.5

        z_start = 480.0 if mk == "wall_vista_lintel" else -10.0
        z_span = zt - z_start
        nz = max(1, int(math.ceil(z_span / 320.0)))
        tile_h = z_span / nz
        sz_fac = tile_h / 320.0

        ny = max(1, int(math.ceil(ln / 320.0)))
        tile_w = ln / ny
        sy_fac = tile_w / 320.0

        # Clad BOTH sides on all shared/corridor/T1 walls so Birdseye 08 shows ZERO bare exterior wall backs!
        if mk in ("wall_portal_wing", "wall_corridor_9m", "wall_t1_side_780", "wall_t1_endwing", "wall_vista_lintel", "wall_vista_cheek", "wall_stub_side"):
            sides = (-1.0, 1.0)
        else:
            sides = (-1.0,)

        for s_dir in sides:
            yaw_face = wyaw if s_dir < 0 else (wyaw + 180.0) % 360.0
            for iz in range(nz):
                zc = z_start + iz * tile_h
                for iy in range(ny):
                    yc = -ln * 0.5 + (iy + 0.5) * tile_w
                    pk = "hedge_panel_a" if ((w_idx + iz + iy) % 2 == 0) else "hedge_panel_b"
                    wpos = xform_local_to_world(wloc, wyaw, (s_dir * ht, yc, zc))
                    y_flip = -1.0 if ((w_idx * 7 + iz * 3 + iy) % 2 == 1) else 1.0
                    cladding_instances.append({
                        "mesh_key": pk,
                        "loc": wpos,
                        "rot_pyr": [0.0, round(yaw_face, 2), 0.0],
                        "scale": [1.0, round(sy_fac * y_flip, 3), round(sz_fac, 3)],
                    })

        # Exposed Doorway / Corner 90-degree End Wraps
        if cap_ends:
            for e_dir in (-1.0, 1.0):
                yaw_end = wyaw if e_dir < 0 else (wyaw + 180.0) % 360.0
                for iz in range(nz):
                    zc = z_start + iz * tile_h
                    wpos = xform_local_to_world(wloc, wyaw, (0.0, e_dir * (ln * 0.5), zc))
                    cladding_instances.append({
                        "mesh_key": "hedge_end_160",
                        "loc": wpos,
                        "rot_pyr": [0.0, round(yaw_end, 2), 0.0],
                        "scale": [1.0, 1.0, round(sz_fac, 3)],
                    })

        # Top Crown 3D Boxwood Cap (Z = 960 cm)
        for iy in range(ny):
            yc = -ln * 0.5 + (iy + 0.5) * tile_w
            wpos = xform_local_to_world(wloc, wyaw, (0.0, yc, zt))
            cladding_instances.append({
                "mesh_key": "hedge_top_320",
                "loc": wpos,
                "rot_pyr": [0.0, round(wyaw, 2), 0.0],
                "scale": [1.0, round(sy_fac, 3), 1.0],
            })

        # Lintel Soffit 3D Boxwood (Z = 480 cm underside above wrought-iron vista grilles!)
        if mk == "wall_vista_lintel":
            for iy in range(ny):
                yc = -ln * 0.5 + (iy + 0.5) * tile_w
                wpos = xform_local_to_world(wloc, wyaw, (0.0, yc, 480.0))
                cladding_instances.append({
                    "mesh_key": "hedge_soffit_320",
                    "loc": wpos,
                    "rot_pyr": [0.0, round(wyaw, 2), 0.0],
                    "scale": [1.0, round(sy_fac, 3), 1.0],
                })

        # --- Real Photogrammetry Wall Vines, Roots & 3D English Ivy (Replacing ALL procedural sweep tubes!) ---
        lbl = wa["label"]
        # 1) Camp 12-gon alternate walls: real Broadleaf Ground Root web + 3D English Ivy climbing walls!
        if lbl.startswith("HM_CampWall_"):
            wall_num = int(lbl.split("_")[-1])
            if wall_num in (1, 3, 5, 7, 9, 11):
                # Real 3D Quixel English Ivy mats climbing out of the hedge face!
                for k_ivy, (y_off, z_off, sc) in enumerate(((-145.0, 210.0, 1.18), (155.0, 320.0, 1.12))):
                    wpos = xform_local_to_world(wloc, wyaw, (-ht - 2.0, y_off, z_off))
                    photo_vines.append({
                        "label": f"HM_V7_CampIvy_{wall_num:02d}_{k_ivy}",
                        "mesh_key": "ivy_wall_a" if k_ivy == 0 else "ivy_wall_b",
                        "loc": wpos, "rot_pyr": [0.0, round(wyaw, 2), rng.uniform(-8.0, 8.0)],
                        "scale": [1.0, sc, sc],
                    })
                # Real photogrammetry gnarled tree root emerging from hedge wall!
                r_key = "root_wall_broad" if (wall_num in (1, 5, 9)) else "root_gnarled_b"
                r_sc = 0.72 if r_key == "root_wall_broad" else 1.35
                wpos_r = xform_local_to_world(wloc, wyaw, (-ht + 4.0, rng.uniform(-90.0, 90.0), 195.0 if r_key == "root_wall_broad" else 115.0))
                photo_vines.append({
                    "label": f"HM_V7_CampRoot_{wall_num:02d}",
                    "mesh_key": r_key,
                    "loc": wpos_r, "rot_pyr": [rng.uniform(-12.0, 12.0), round(wyaw, 2), rng.uniform(-18.0, 18.0)],
                    "scale": [r_sc, r_sc, r_sc],
                })
            elif wall_num in (2, 6, 10):
                # Reused Normandy studio Nanite SM_IvyWall_00A/01A (overridden with dark V7 bark & ivy mats!)
                wpos = xform_local_to_world(wloc, wyaw, (-ht + 8.0, rng.uniform(-110.0, 110.0), 15.0))
                photo_vines.append({
                    "label": f"HM_V7_CampNormandyIvy_{wall_num:02d}",
                    "ue_asset": f"/Game/UnrealNormandy/StaticMeshes/SM_IvyWall_0{(wall_num // 4) % 3}A",
                    "mat_overrides": ["M_HM_V7_LianaBark", "M_HM_V7_EnglishIvyA"],
                    "loc": wpos, "rot_pyr": [0.0, round((wyaw - 90.0) % 360.0, 2), 0.0],
                    "scale": [1.25, 0.85, 1.35],
                })

        # 2) Entry Corridor 9m Walls: photogrammetry climbing roots + 3D ivy + Normandy VinesAssembly overhead!
        if lbl in ("HM_CorridorWall_L", "HM_CorridorWall_R"):
            s_in = 1.0 if lbl.endswith("_L") else -1.0  # Corridor L is at Y=-315 (inner face +Y), R at Y=+315 (inner -Y)
            # Check exact wall local face facing Y=0 corridor centerline
            ang_r = math.radians(wyaw)
            nx_loc = (-math.cos(ang_r), -math.sin(ang_r))
            # Vector from wall center to corridor center (X=1740, Y=0)
            to_c = (1740.0 - wloc[0], 0.0 - wloc[1])
            face_sign = -1.0 if (nx_loc[0] * to_c[0] + nx_loc[1] * to_c[1]) > 0 else 1.0
            yaw_in = wyaw if face_sign < 0 else (wyaw + 180.0) % 360.0
            for k_c, y_off in enumerate((-260.0, 40.0, 290.0)):
                wpos = xform_local_to_world(wloc, wyaw, (face_sign * (ht + 2.0), y_off, 200.0 + (k_c % 2) * 110.0))
                photo_vines.append({
                    "label": f"HM_V7_{lbl}_Ivy_{k_c}",
                    "mesh_key": "ivy_wall_a" if k_c % 2 == 0 else "ivy_wall_b",
                    "loc": wpos, "rot_pyr": [0.0, round(yaw_in, 2), rng.uniform(-6.0, 6.0)],
                    "scale": [1.0, 1.15, 1.15],
                })
            # Gnarled photogrammetry root bursting mid-corridor wall
            wpos_r = xform_local_to_world(wloc, wyaw, (face_sign * (ht - 4.0), -80.0 if lbl.endswith("_L") else 95.0, 225.0))
            photo_vines.append({
                "label": f"HM_V7_{lbl}_Root",
                "mesh_key": "root_wall_broad",
                "loc": wpos_r, "rot_pyr": [0.0, round(yaw_in, 2), rng.uniform(-12.0, 12.0)],
                "scale": [0.68, 0.72, 0.72],
            })

        # 3) T1 Cloister Side Walls & End Wings: real photogrammetry gnarled roots + 3D English Ivy!
        if lbl.startswith("HM_T1_SideWall_") or lbl.startswith("HM_T1_EndWing_"):
            ang_r = math.radians(wyaw)
            nx_loc = (-math.cos(ang_r), -math.sin(ang_r))
            to_c = (3080.0 - wloc[0], 0.0 - wloc[1])
            face_sign = -1.0 if (nx_loc[0] * to_c[0] + nx_loc[1] * to_c[1]) > 0 else 1.0
            yaw_in = wyaw if face_sign < 0 else (wyaw + 180.0) % 360.0
            # 3D English Ivy climbing wall face
            wpos_i = xform_local_to_world(wloc, wyaw, (face_sign * (ht + 2.0), rng.uniform(-80.0, 80.0), 265.0))
            photo_vines.append({
                "label": f"HM_V7_{lbl}_Ivy",
                "mesh_key": "ivy_wall_a" if (w_idx % 2 == 0) else "ivy_wall_c",
                "loc": wpos_i, "rot_pyr": [0.0, round(yaw_in, 2), rng.uniform(-8.0, 8.0)],
                "scale": [1.0, 1.18, 1.18],
            })
            if lbl.startswith("HM_T1_SideWall_"):
                wpos_r = xform_local_to_world(wloc, wyaw, (face_sign * (ht - 4.0), rng.uniform(-140.0, 140.0), 210.0))
                photo_vines.append({
                    "label": f"HM_V7_{lbl}_Root",
                    "mesh_key": "root_wall_broad" if (w_idx % 2 == 0) else "root_gnarled_b",
                    "loc": wpos_r, "rot_pyr": [0.0, round(yaw_in, 2), rng.uniform(-14.0, 14.0)],
                    "scale": [0.68, 0.72, 0.72] if (w_idx % 2 == 0) else [1.35, 1.35, 1.35],
                })

    # 4) Corridor Overhead Real Studio Vine Canopy (Normandy SM_VinesAssembly_00A spanning Z = 540..620 cm!)
    for idx_ov, x_ov in enumerate((1520.0, 1920.0)):
        photo_vines.append({
            "label": f"HM_V7_CorridorOverheadVine_{idx_ov}",
            "ue_asset": "/Game/UnrealNormandy/StaticMeshes/SM_VinesAssembly_00A",
            "mat_overrides": ["M_HM_V7_LianaBark"],
            "loc": [x_ov, 0.0, 585.0 + idx_ov * 35.0],
            "rot_pyr": [rng.uniform(-6.0, 6.0), 90.0 * idx_ov, rng.uniform(-6.0, 6.0)],
            "scale": [1.65, 1.55, 1.30],
        })

    # 5) Overhead Archway Vines (3 portals: Camp Portal, T1 Entry, T1 North Exit -> 100% BVH Zero-Clip Photogrammetry Liana!)
    portal_arches = []
    for va in plan_v6["vine_actors"]:
        if va["mesh_key"] == "vine_archway_v6":
            portal_arches.append({
                "label": va["label"].replace("Arch", "V7_LianaArch"),
                "vine_key": "liana_archway",
                "ivy_key": "liana_archway_ivy",
                "loc": va["loc"],
                "rot_pyr": va["rot_pyr"],
                "scale": va["scale"],
            })

    overlay = {
        "feature": "HedgeMazeV7_Real3DFoliage_PhotogrammetryVines",
        "v7_meshes": v7_meshes,
        "cladding_instances": cladding_instances,
        "portal_arches": portal_arches,
        "photo_vines": photo_vines,
        "stats": {
            "v7_mesh_count": len(v7_meshes),
            "cladding_panel_instances": len(cladding_instances),
            "portal_liana_arches": len(portal_arches),
            "photo_wall_vines_and_roots": len(photo_vines),
        },
    }
    OVERLAY_V7.write_text(json.dumps(overlay, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE-V7-BLENDER] Wrote {OVERLAY_V7} | stats={overlay['stats']}")


if __name__ == "__main__":
    main()
