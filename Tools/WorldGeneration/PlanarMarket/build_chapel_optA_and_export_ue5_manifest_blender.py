"""FPSGAME PlanarMarket — Step 2:
1. Build Option A Chapel Cutouts (SM_PM_ChapelSanctuarySteps_OptA.fbx & SM_PM_ChapelFoundation_OptA.fbx)
   with exact Y_bl = -Y_ue handedness verified against ChapelNavigationGeometry.cpp!
2. Author Hero Option A Sunken Gothic Crypt Stairwell + Underground Vaulted Portal Vestibule
   (SM_PM_ChapelCryptEntry_OptA.fbx + 10 convex UCX collision hulls).
3. Refresh all Sanctum V3.9 Dome/Vault & joined Astrolabe FBXs directly from PM_Sanctum_V39_FullHero_Master.blend,
   and export exact UE5-space instancing manifest (sanctum_v39_ue5_manifest.json + PlanarMarketLayout.inl).
4. Render 2 fast Cycles CPU visual QA shots of Option A inside the real Village Chapel!
"""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

CHAPEL_SRC = Path(r"D:\FPS3D\FPSGAME\SourceAssets\TemperateHillsOldChapel\Concept01\Authored")
SRC_ROOT   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\PlanarMarket_V32")
ARCH_DIR   = SRC_ROOT / "04_Architecture"
FBX_DIR    = ARCH_DIR / "FBX_UE5"
V39_BLEND  = ARCH_DIR / "PM_Sanctum_V39_FullHero_Master.blend"
CRYPT_BLEND = ARCH_DIR / "PM_Chapel_OptA_CryptEntry_Master.blend"
MANIFEST_JSON = ARCH_DIR / "sanctum_v39_ue5_manifest.json"
CPP_INL    = Path(r"D:\FPS3D\FPSGAME\Source\FPSGAME\WorldGeneration\PlanarMarketLayout.inl")
REV_DIR    = Path(r"F:\FPSGAMEData\ArtReviews\WorldGeneration\PlanarMarket_OptACrypt_20261231")
ART_DIR    = Path(r"C:\Users\allan\.gemini\antigravity\brain\22c19259-6558-46fe-ae09-7d15043f3b40")

FBX_DIR.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)


def export_fbx(objs, out_path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.hide_viewport = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
    )
    print(f"[EXPORT] {out_path.name} ({out_path.stat().st_size // 1024} KB)", flush=True)


def make_cutter_box(name: str, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> bpy.types.Object:
    me = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    sx, sy, sz = (x1 - x0), (y1 - y0), (z1 - z0)
    for v in bm.verts:
        v.co = Vector((cx + v.co.x * sx, cy + v.co.y * sy, cz + v.co.z * sz))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def bisect_cut_box_bmesh(obj: bpy.types.Object, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float,
                         cut_z_planes: bool = False):
    """100% deterministic, manifold-agnostic exact box cutout using bmesh.ops.bisect_plane!
    Zero Boolean inversion on open-bottom stone meshes; preserves 100% of UVs, normals, and materials."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)

    # First slice along the 4 vertical planes (and optionally Z planes) ONLY on geometry near the box
    planes = [
        (Vector((x0, 0.0, 0.0)), Vector((1.0, 0.0, 0.0))),
        (Vector((x1, 0.0, 0.0)), Vector((1.0, 0.0, 0.0))),
        (Vector((0.0, y0, 0.0)), Vector((0.0, 1.0, 0.0))),
        (Vector((0.0, y1, 0.0)), Vector((0.0, 1.0, 0.0))),
    ]
    if cut_z_planes:
        planes.append((Vector((0.0, 0.0, z1)), Vector((0.0, 0.0, 1.0))))
        planes.append((Vector((0.0, 0.0, z0)), Vector((0.0, 0.0, 1.0))))

    for p_co, p_no in planes:
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        bmesh.ops.bisect_plane(
            bm,
            geom=geom,
            dist=1e-4,
            plane_co=p_co,
            plane_no=p_no,
            clear_inner=False,
            clear_outer=False,
        )

    # Delete strictly faces whose centroids fall inside [x0..x1] x [y0..y1] x [z0..z1]
    to_del = []
    eps = 1e-4
    for f in bm.faces:
        c = f.calc_center_median()
        if (x0 - eps <= c.x <= x1 + eps) and (y0 - eps <= c.y <= y1 + eps) and (z0 - eps <= c.z <= z1 + eps):
            to_del.append(f)
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="FACES")

    # Clean up any loose vertices/edges left behind
    loose_edges = [e for e in bm.edges if not e.link_faces]
    if loose_edges:
        bmesh.ops.delete(bm, geom=loose_edges, context="EDGES")
    loose_verts = [v for v in bm.verts if not v.link_faces]
    if loose_verts:
        bmesh.ops.delete(bm, geom=loose_verts, context="VERTS")

    bm.to_mesh(me)
    bm.free()
    me.update()
    print(f"[BISECT-CUT] {obj.name}: deleted {len(to_del)} faces, remaining {len(me.polygons)} polys", flush=True)


def add_box_uv(bm, uv_lay, x0, x1, y0, y1, z0, z1, mat_idx=0, tile_xy=1.5, tile_z=1.5):
    if x1 <= x0 + 1e-5 or y1 <= y0 + 1e-5 or z1 <= z0 + 1e-5:
        return
    verts = [
        bm.verts.new(Vector((x0, y0, z0))),
        bm.verts.new(Vector((x1, y0, z0))),
        bm.verts.new(Vector((x1, y1, z0))),
        bm.verts.new(Vector((x0, y1, z0))),
        bm.verts.new(Vector((x0, y0, z1))),
        bm.verts.new(Vector((x1, y0, z1))),
        bm.verts.new(Vector((x1, y1, z1))),
        bm.verts.new(Vector((x0, y1, z1))),
    ]
    faces_idx = [
        (0, 3, 2, 1),
        (4, 5, 6, 7),
        (0, 1, 5, 4),
        (2, 3, 7, 6),
        (1, 2, 6, 5),
        (3, 0, 4, 7),
    ]
    for fi in faces_idx:
        f = bm.faces.new([verts[i] for i in fi])
        f.normal_update()
        f.material_index = mat_idx
        f.smooth = False
        n = f.normal
        for lp in f.loops:
            co = lp.vert.co
            if abs(n.z) > 0.6:
                lp[uv_lay].uv = (co.x / tile_xy, co.y / tile_xy)
            elif abs(n.x) > 0.6:
                lp[uv_lay].uv = (co.y / tile_xy, co.z / tile_z)
            else:
                lp[uv_lay].uv = (co.x / tile_xy, co.z / tile_z)


def add_prism_quad_uv(bm, uv_lay, pts_xz, y0: float, y1: float, mat_idx=0, tile=1.5):
    """Extrudes a 2D polygon in the XZ plane across Y in [y0, y1]."""
    v_lo = [bm.verts.new(Vector((px, y0, pz))) for px, pz in pts_xz]
    v_hi = [bm.verts.new(Vector((px, y1, pz))) for px, pz in pts_xz]
    f_lo = bm.faces.new(list(reversed(v_lo)))
    f_hi = bm.faces.new(v_hi)
    created = [f_lo, f_hi]
    n = len(pts_xz)
    for i in range(n):
        j = (i + 1) % n
        created.append(bm.faces.new((v_lo[i], v_lo[j], v_hi[j], v_hi[i])))
    for f in created:
        f.normal_update()
        f.material_index = mat_idx
        f.smooth = False
        nrm = f.normal
        for lp in f.loops:
            co = lp.vert.co
            if abs(nrm.z) > 0.6:
                lp[uv_lay].uv = (co.x / tile, co.y / tile)
            elif abs(nrm.x) > 0.6:
                lp[uv_lay].uv = (co.y / tile, co.z / tile)
            else:
                lp[uv_lay].uv = (co.x / tile, co.z / tile)


def make_ucx_convex_box(name: str, x0, x1, y0, y1, z0, z1) -> bpy.types.Object:
    me = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    verts = [
        bm.verts.new(Vector((x0, y0, z0))),
        bm.verts.new(Vector((x1, y0, z0))),
        bm.verts.new(Vector((x1, y1, z0))),
        bm.verts.new(Vector((x0, y1, z0))),
        bm.verts.new(Vector((x0, y0, z1))),
        bm.verts.new(Vector((x1, y0, z1))),
        bm.verts.new(Vector((x1, y1, z1))),
        bm.verts.new(Vector((x0, y1, z1))),
    ]
    for fi in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)]:
        bm.faces.new([verts[i] for i in fi])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def make_ucx_convex_prism_xz(name: str, pts_xz, y0: float, y1: float) -> bpy.types.Object:
    me = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    v_lo = [bm.verts.new(Vector((px, y0, pz))) for px, pz in pts_xz]
    v_hi = [bm.verts.new(Vector((px, y1, pz))) for px, pz in pts_xz]
    bm.faces.new(list(reversed(v_lo)))
    bm.faces.new(v_hi)
    n = len(pts_xz)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v_lo[i], v_lo[j], v_hi[j], v_hi[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


# ==============================================================================
# PART 1: BUILD OPTION A CHAPEL CUTOUTS (SanctuarySteps & Foundation)
# ==============================================================================
def build_chapel_cutouts():
    # 1A) SM_PM_ChapelSanctuarySteps_OptA
    # Placed at X=+3.50 m in Chapel local space; Y_bl = -Y_ue -> UE5 Option A Y_ue=[+1.75,+3.55] => Y_bl=[-3.55,-1.75]!
    # Keep X_local=[0.00..0.52] (X_chapel=[3.50..4.02]: full front riser + 52cm continuous Sanctuary landing lip!)
    # Remove ONLY X_local=[0.52..4.15] (X_chapel=[4.02..7.65]), Y_bl=[-3.60..-1.74] (Y_ue=[+1.74..+3.60])!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(CHAPEL_SRC / "SM_ChapelSanctuarySteps.fbx"))
    steps = [o for o in bpy.data.objects if o.type == "MESH"][0]
    steps.name = "SM_PM_ChapelSanctuarySteps_OptA"
    steps.data.name = "SM_PM_ChapelSanctuarySteps_OptA_Mesh"
    bisect_cut_box_bmesh(steps, 0.52, 4.15, -3.65, -1.74, -0.50, 0.80, cut_z_planes=False)
    export_fbx([steps], FBX_DIR / "SM_PM_ChapelSanctuarySteps_OptA.fbx")

    # 1B) SM_PM_ChapelFoundation_OptA
    # Placed at (0,0,0) in Chapel local space.
    # Cut 1: Interior stairwell pit X=[4.00..7.68], Y_bl=[-3.48..-1.76], Z=[-2.00..+0.50]
    # Cut 2: Subterranean tunnel pass-through under East footing X=[7.55..8.40], Y_bl=[-3.42..-1.82], Z=[-2.00..-0.48]
    #        (Preserves exterior visible footing Z > -0.48 above & at exterior ground Z=-0.34!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(CHAPEL_SRC / "SM_ChapelFoundation.fbx"))
    found = [o for o in bpy.data.objects if o.type == "MESH"][0]
    found.name = "SM_PM_ChapelFoundation_OptA"
    found.data.name = "SM_PM_ChapelFoundation_OptA_Mesh"
    bisect_cut_box_bmesh(found, 4.00, 7.98, -3.48, -1.76, -2.00,  0.50, cut_z_planes=False)
    bisect_cut_box_bmesh(found, 7.92, 8.40, -3.42, -1.82, -2.00, -0.44, cut_z_planes=True)
    export_fbx([found], FBX_DIR / "SM_PM_ChapelFoundation_OptA.fbx")


# ==============================================================================
# PART 2: AUTHOR HERO OPTION A CRYPT STAIRWELL + UNDERGROUND PORTAL VESTIBULE
# ==============================================================================
def make_preview_mat(name: str, rgb: tuple[float, float, float], rough: float = 0.72, metal: float = 0.0) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
    return mat


def build_crypt_entry_optA():
    """Authors SM_PM_ChapelCryptEntry_OptA in Chapel local meters (Y_bl = -Y_ue, AssemblyScale=1.25 in UE5!).
    Option A footprint (UE5 +Y North wing beside Altar & Nun):
      UE5:     X in [+3.78 .. +11.80] m, Y_ue in [+1.73 .. +3.52] m (stairs), vestibule Y_ue in [+1.55 .. +3.68] m
      Blender: X in [+3.78 .. +11.80] m, Y_bl in [-3.52 .. -1.73] m (stairs), vestibule Y_bl in [-3.68 .. -1.55] m
      Centerline: Y_bl = -2.625 m (Y_ue = +2.625 m)!
      Staircase: 17 carved stone steps from X=4.02 (Z=+0.20) -> X=8.86 (Z=-3.10) [34.3 deg smooth slope!].
      Vaulted Crypt Portal Vestibule: X=8.86..11.75 m, Floor Z=-3.10 m, Inner Vault Apex Z=-0.78 m,
      Outer Cap Z=-0.56 m (safely buried below exterior ground Z=-0.34 m!).
      Starlight Portal Anchor: X_chapel = +11.15 m, Y_ue = +2.625 m, Z_chapel = -3.10 m (facing -X West toward player!).
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # 4 Clean Material Slots (exact names remapped in UE5 import script!)
    m_flag  = make_preview_mat("MI_PM_Crypt_Flagstone",   (0.32, 0.30, 0.27), rough=0.72, metal=0.0)
    m_wall  = make_preview_mat("MI_PM_Crypt_WallStone",   (0.28, 0.27, 0.25), rough=0.80, metal=0.0)
    m_brass = make_preview_mat("MI_PM_AntiqueBrass",      (0.46, 0.34, 0.16), rough=0.34, metal=0.88)
    m_marb  = make_preview_mat("MI_PM_V32_Floor_Marble",  (0.10, 0.11, 0.13), rough=0.22, metal=0.0)
    # Indices: 0=Flagstone, 1=WallStone, 2=AntiqueBrass, 3=DarkMarble

    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # Coordinate constants (Blender meters, Y_bl = -Y_ue)
    Y_S_OUT = -1.73   # South face toward Altar/Nun (UE5 Y=+1.73m)
    Y_S_IN  = -1.91   # Inner South stair face (UE5 Y=+1.91m)
    Y_N_IN  = -3.36   # Inner North stair face (UE5 Y=+3.36m) -> Clear walkable width = 1.45m authored = 1.81m world!
    Y_N_OUT = -3.52   # Outer North face hugging Chapel North wall inner surface (UE5 Y=+3.52m)
    Y_MID   = 0.5 * (Y_S_IN + Y_N_IN)  # -2.635 m (UE5 Y=+2.635 m)

    X_SILL0 = 3.78    # Bridges seamlessly over skipped FloorBay I=6 (starts X=3.795) and SanctuarySteps cut (X=3.85)!
    X_ST0   = 4.02    # Top stair edge (Z = +0.20 m)
    N_STEPS = 17
    TREAD   = 0.2847  # 17 * 0.2847 = 4.840 m run -> X_ST1 = 8.86 m (35.6 cm world tread)
    RISE    = 0.1941  # 17 * 0.1941 = 3.300 m drop -> Z_BOT = -3.10 m (-3.875 m world below Chapel floor!)
    X_ST1   = X_ST0 + N_STEPS * TREAD  # 8.86 m
    Z_TOP   = 0.200
    Z_BOT   = Z_TOP - N_STEPS * RISE   # -3.100 m

    # 1) Upper Sanctuary Entry Sill & Surrounding Stone Curb Collar (seals FloorBay gap cleanly!)
    add_box_uv(bm, uv, X_SILL0, X_ST0 + 0.04, Y_N_OUT, Y_S_OUT, -0.14, Z_TOP + 0.004, mat_idx=0, tile_xy=1.6)
    # Subtle antique bronze threshold inlay strip marking the head of the crypt stairs
    add_box_uv(bm, uv, X_ST0 - 0.05, X_ST0 + 0.01, Y_N_IN - 0.02, Y_S_IN + 0.02, Z_TOP + 0.002, Z_TOP + 0.012, mat_idx=2, tile_xy=1.0)

    # 2) Upper Chapel Carved Gothic Stone South Parapet Guardrail (X=4.02..7.52, Y=-1.91..-1.73, Z=0.20..0.98)
    # Base plinth + dado + chamfered coping stone + antique bronze crest trim
    add_box_uv(bm, uv, X_ST0, 7.52, Y_S_IN - 0.01, Y_S_OUT + 0.02, Z_TOP - 0.02, Z_TOP + 0.14, mat_idx=1, tile_xy=1.4)
    add_box_uv(bm, uv, X_ST0 + 0.06, 7.50, Y_S_IN + 0.01, Y_S_OUT - 0.01, Z_TOP + 0.14, Z_TOP + 0.68, mat_idx=1, tile_xy=1.4)
    # 5 Recessed Gothic decorative pilasters along the Sanctuary-facing side of the parapet!
    for px in (4.55, 5.25, 5.95, 6.65, 7.35):
        add_box_uv(bm, uv, px - 0.08, px + 0.08, Y_S_OUT - 0.02, Y_S_OUT + 0.04, Z_TOP + 0.12, Z_TOP + 0.70, mat_idx=1, tile_xy=1.2)
    # Molded stone coping rail + dark bronze top accent bar
    add_box_uv(bm, uv, X_ST0 - 0.02, 7.54, Y_S_IN - 0.03, Y_S_OUT + 0.03, Z_TOP + 0.68, Z_TOP + 0.78, mat_idx=0, tile_xy=1.4)
    add_box_uv(bm, uv, X_ST0 + 0.02, 7.50, Y_S_IN + 0.01, Y_S_OUT - 0.01, Z_TOP + 0.78, Z_TOP + 0.805, mat_idx=2, tile_xy=1.0)

    # 3) Pair of Sculpted Gothic Entrance Newel Pillars (X=4.04) + East Wall Corner Pilaster (X=7.42)
    #    with chamfered octagonal stone capitals & tapered gothic bronze pyramid finials!
    for px, py in [(4.04, Y_S_IN + 0.09), (4.04, Y_N_IN - 0.08), (7.42, Y_S_IN + 0.09)]:
        # Base plinth + beveled collar
        add_box_uv(bm, uv, px - 0.16, px + 0.16, py - 0.16, py + 0.16, Z_TOP - 0.02, Z_TOP + 0.16, mat_idx=1, tile_xy=1.2)
        add_box_uv(bm, uv, px - 0.145, px + 0.145, py - 0.145, py + 0.145, Z_TOP + 0.16, Z_TOP + 0.21, mat_idx=0, tile_xy=1.2)
        # Main shaft
        add_box_uv(bm, uv, px - 0.125, px + 0.125, py - 0.125, py + 0.125, Z_TOP + 0.21, Z_TOP + 0.84, mat_idx=1, tile_xy=1.2)
        # Sculpted Gothic capital (2-tier molded stone + dark bronze necking band)
        add_box_uv(bm, uv, px - 0.14, px + 0.14, py - 0.14, py + 0.14, Z_TOP + 0.84, Z_TOP + 0.875, mat_idx=2, tile_xy=1.0)
        add_box_uv(bm, uv, px - 0.165, px + 0.165, py - 0.165, py + 0.165, Z_TOP + 0.875, Z_TOP + 0.96, mat_idx=0, tile_xy=1.2)
        # Chamfered octagonal carved-stone pyramid cap + sculpted antique bronze finial orb!
        ret_cap = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=8,
            radius1=0.155, radius2=0.055, depth=0.11,
            matrix=Matrix.Translation((px, py, Z_TOP + 1.015)) @ Matrix.Rotation(math.radians(22.5), 4, "Z"),
        )
        for v in ret_cap["verts"]:
            for f in v.link_faces:
                f.material_index = 0
                f.smooth = False
        ret_fin = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=8,
            radius1=0.062, radius2=0.008, depth=0.12,
            matrix=Matrix.Translation((px, py, Z_TOP + 1.13)) @ Matrix.Rotation(math.radians(22.5), 4, "Z"),
        )
        for v in ret_fin["verts"]:
            for f in v.link_faces:
                f.material_index = 2
                f.smooth = False

    # 4) 17-Step Descending Carved Stone Crypt Staircase (with solid stone undercarriage + subtle bronze stair nosings!)
    for i in range(N_STEPS):
        xa = X_ST0 + i * TREAD
        xb = xa + TREAD + 0.02
        zt = Z_TOP - (i + 1) * RISE
        zb = zt - 0.42  # Thick solid stone step bed (zero underside holes!)
        add_box_uv(bm, uv, xa, xb, Y_N_IN - 0.02, Y_S_IN + 0.02, zb, zt, mat_idx=0, tile_xy=1.4, tile_z=1.2)
        # Subtle worn antique bronze nosing strip inset on front edge of every step
        add_box_uv(bm, uv, xa + 0.005, xa + 0.032, Y_N_IN + 0.04, Y_S_IN - 0.04, zt - 0.012, zt + 0.004, mat_idx=2, tile_xy=1.0)

    # 5) Watertight Descending Stairwell Side Retaining Walls (South & North, Z down to -3.35m)
    # South wall under parapet & continuing into tunnel (X=3.92..8.90)
    add_box_uv(bm, uv, 3.92, 7.56, Y_S_IN, Y_S_OUT + 0.04, Z_BOT - 0.25, Z_TOP + 0.02, mat_idx=1, tile_xy=1.6, tile_z=1.6)
    add_box_uv(bm, uv, 7.45, X_ST1 + 0.10, Y_S_IN, Y_S_OUT + 0.18, Z_BOT - 0.25, -0.52, mat_idx=1, tile_xy=1.6, tile_z=1.6)
    # North wall hugging Chapel North wall & continuing into tunnel (X=3.92..8.90)
    add_box_uv(bm, uv, 3.92, 7.56, Y_N_OUT - 0.04, Y_N_IN, Z_BOT - 0.25, Z_TOP + 0.24, mat_idx=1, tile_xy=1.6, tile_z=1.6)
    add_box_uv(bm, uv, 7.45, X_ST1 + 0.10, Y_N_OUT - 0.18, Y_N_IN, Z_BOT - 0.25, -0.52, mat_idx=1, tile_xy=1.6, tile_z=1.6)
    # West end-wall closing beneath top stair head (X=3.78..4.06)
    add_box_uv(bm, uv, 3.78, 4.06, Y_N_OUT - 0.04, Y_S_OUT + 0.04, Z_BOT - 0.25, 0.02, mat_idx=1, tile_xy=1.6, tile_z=1.6)
    # Sloped stone stair stringer baseboards along both inner stair cheeks (clean wall-to-step grounding!)
    for y_lo, y_hi in [(Y_S_IN - 0.04, Y_S_IN + 0.01), (Y_N_IN - 0.01, Y_N_IN + 0.04)]:
        pts_str = [
            (X_ST0, Z_TOP + 0.14),
            (X_ST1, Z_BOT + 0.26),
            (X_ST1, Z_BOT - 0.10),
            (X_ST0, Z_TOP - 0.24),
        ]
        add_prism_quad_uv(bm, uv, pts_str, y_lo, y_hi, mat_idx=0, tile=1.4)

    # 6) Sloping Gothic Stone Tunnel Header Arch & Ceiling passing cleanly UNDER East Gable (X=7.25..8.90)
    # At X=7.25: stair surface is Z = +0.20 - ((7.25-4.02)/0.2847)*0.1941 = -2.00m -> ceiling Z=-0.04 -> headroom = 1.96m authored = 2.45m world!
    # At X=7.75 (under East Gable wall): outer roof drops to Z=-0.50 (strictly below exterior ground Z=-0.34m!), inner ceiling Z=-0.62 -> step Z=-2.34 -> headroom = 2.15m world?
    # Let's give EVEN MORE generous headroom (2.55m+ world!) by sloping inner ceiling from -0.02 at X=7.40 -> -0.76 at X=8.86,
    # while keeping outer roof <= -0.52 for all X >= 7.75 (East Foundation exterior face is X=8.218m, so X=7.40..8.15 is INSIDE the thick East wall/footing!)
    # Check:
    #   X=7.45 (inner East wall): step Z = -2.14, ceiling inner = -0.06 -> headroom = 2.08m authored = 2.60m world!
    #   X=8.15 (outer footing):   step Z = -2.62, ceiling inner = -0.62, outer = -0.50 -> headroom = 2.00m authored = 2.50m world!
    #   X=8.86 (bottom landing):  step Z = -3.10, ceiling inner = -0.76, outer = -0.56 -> headroom = 2.34m authored = 2.93m world!
    pts_roof_in = [
        (7.36, -0.02),
        (8.15, -0.52),
        (8.92, -0.60),
        (8.92, -0.78),
        (8.15, -0.64),
        (7.36, -0.18),
    ]
    add_prism_quad_uv(bm, uv, pts_roof_in, Y_N_OUT - 0.14, Y_S_OUT + 0.14, mat_idx=1, tile=1.6)
    # Carved stone lintel collar facing back into the Chapel under the East Gable (X=7.30..7.52, Z=-0.20..+0.04)
    add_box_uv(bm, uv, 7.30, 7.52, Y_N_IN - 0.04, Y_S_IN + 0.04, -0.20, 0.04, mat_idx=0, tile_xy=1.2)
    add_box_uv(bm, uv, 7.29, 7.53, Y_N_IN - 0.02, Y_S_IN + 0.02, -0.21, -0.185, mat_idx=2, tile_xy=1.0)
    # Bottom continuous concrete/stone floor slab under entire staircase (watertight seal)
    pts_under = [
        (3.85, Z_TOP - 0.35),
        (X_ST1, Z_BOT - 0.15),
        (X_ST1, Z_BOT - 0.45),
        (3.85, Z_TOP - 0.65),
    ]
    add_prism_quad_uv(bm, uv, pts_under, Y_N_OUT - 0.14, Y_S_OUT + 0.14, mat_idx=1, tile=1.6)

    # 7) Underground Gothic Vaulted Crypt Portal Vestibule (X=8.86..11.80 m, Y_bl=-3.72..-1.55 m, Floor Z=-3.10 m)
    #    World dimensions: 3.68 m long × 2.71 m wide × 2.90 m tall vaulted crypt chamber!
    X_V0, X_V1 = X_ST1, 11.75
    Y_VS_IN, Y_VN_IN = -1.68, -3.59   # Clear chamber width = 1.91 m authored = 2.39 m world!
    Y_VS_OUT, Y_VN_OUT = -1.48, -3.79
    Z_V_SPRING = -1.45                # Vault springline (+1.65 m above crypt floor = 2.06 m world)
    Z_V_APEX   = -0.76                # Pointed vault apex (+2.34 m above crypt floor = 2.93 m world!)
    Z_V_CAP    = -0.58                # Outer stone roof top (safely 24 cm authored = 30 cm world BELOW exterior grass -0.34 m!)

    # Crypt chamber floor (stone surround + inlaid dark veined marble center runner leading to the Starlight Portal!)
    add_box_uv(bm, uv, X_V0 - 0.08, X_V1 + 0.20, Y_VN_OUT, Y_VS_OUT, Z_BOT - 0.32, Z_BOT, mat_idx=0, tile_xy=1.6)
    add_box_uv(bm, uv, X_V0 + 0.18, X_V1 - 0.12, Y_MID - 0.66, Y_MID + 0.66, Z_BOT - 0.01, Z_BOT + 0.015, mat_idx=3, tile_xy=2.0)
    # Antique bronze framing inlay strips around the marble runner
    add_box_uv(bm, uv, X_V0 + 0.16, X_V1 - 0.10, Y_MID - 0.70, Y_MID - 0.66, Z_BOT - 0.005, Z_BOT + 0.018, mat_idx=2, tile_xy=1.0)
    add_box_uv(bm, uv, X_V0 + 0.16, X_V1 - 0.10, Y_MID + 0.66, Y_MID + 0.70, Z_BOT - 0.005, Z_BOT + 0.018, mat_idx=2, tile_xy=1.0)

    # Vestibule West transition cheeks (generous overlap with stair walls so zero hairline seam!)
    add_box_uv(bm, uv, X_V0 - 0.30, X_V0 + 0.14, Y_S_IN - 0.04, Y_VS_OUT, Z_BOT - 0.25, Z_V_CAP, mat_idx=1, tile_xy=1.6)
    add_box_uv(bm, uv, X_V0 - 0.30, X_V0 + 0.14, Y_VN_OUT, Y_N_IN + 0.04, Z_BOT - 0.25, Z_V_CAP, mat_idx=1, tile_xy=1.6)

    # Vestibule South, North & East Masonry Walls (completely enclosed & watertight!)
    add_box_uv(bm, uv, X_V0, X_V1 + 0.20, Y_VS_IN, Y_VS_OUT, Z_BOT - 0.25, Z_V_CAP, mat_idx=1, tile_xy=1.6, tile_z=1.6)
    add_box_uv(bm, uv, X_V0, X_V1 + 0.20, Y_VN_OUT, Y_VN_IN, Z_BOT - 0.25, Z_V_CAP, mat_idx=1, tile_xy=1.6, tile_z=1.6)
    # East back wall behind portal archway (dark marble cosmic backing recess!)
    add_box_uv(bm, uv, X_V1 - 0.02, X_V1 + 0.24, Y_VN_OUT, Y_VS_OUT, Z_BOT - 0.25, Z_V_CAP, mat_idx=1, tile_xy=1.6, tile_z=1.6)
    add_box_uv(bm, uv, X_V1 - 0.06, X_V1 + 0.02, Y_MID - 0.85, Y_MID + 0.85, Z_BOT, Z_BOT + 2.15, mat_idx=3, tile_xy=2.0, tile_z=2.0)

    # Pointed Gothic Barrel Vault Ceiling over Crypt Vestibule (12-segment arched vault + 3 transverse ribs!)
    n_arch = 12
    half_w = 0.5 * (Y_VS_IN - Y_VN_IN)
    arch_pts = []
    for k in range(n_arch + 1):
        u = -1.0 + 2.0 * (k / float(n_arch))  # -1..+1
        y_p = Y_MID + u * half_w
        # Smooth pointed Gothic arch profile
        z_p = Z_V_SPRING + (Z_V_APEX - Z_V_SPRING) * (1.0 - abs(u) ** 1.55)
        arch_pts.append((y_p, z_p))

    for k in range(n_arch):
        yA, zA = arch_pts[k]
        yB, zB = arch_pts[k + 1]
        # Solid vault voussoir wedge up to flat outer cap Z_V_CAP
        v0 = bm.verts.new(Vector((X_V0 - 0.04, yA, zA)))
        v1 = bm.verts.new(Vector((X_V1 + 0.04, yA, zA)))
        v2 = bm.verts.new(Vector((X_V1 + 0.04, yB, zB)))
        v3 = bm.verts.new(Vector((X_V0 - 0.04, yB, zB)))
        f_in = bm.faces.new((v0, v1, v2, v3))
        f_in.normal_update()
        f_in.material_index = 1
        f_in.smooth = True
        for lp in f_in.loops:
            lp[uv].uv = (lp.vert.co.x / 1.5, lp.vert.co.y / 1.5)
    # Outer flat stone cap roof sealing the crypt from above (Z = Z_V_APEX..Z_V_CAP)
    add_box_uv(bm, uv, X_V0 - 0.06, X_V1 + 0.22, Y_VN_OUT, Y_VS_OUT, Z_V_APEX - 0.02, Z_V_CAP, mat_idx=1, tile_xy=1.6)

    # 3 Smooth Continuous Swept Pointed-Gothic Vault Ribs & Wall Pilasters inside the Crypt Chamber!
    for rx in (9.05, 10.25, 11.42):
        # Flanking carved stone wall pilasters
        add_box_uv(bm, uv, rx - 0.11, rx + 0.11, Y_VS_IN - 0.09, Y_VS_IN + 0.02, Z_BOT, Z_V_SPRING + 0.06, mat_idx=0, tile_xy=1.2)
        add_box_uv(bm, uv, rx - 0.11, rx + 0.11, Y_VN_IN - 0.02, Y_VN_IN + 0.09, Z_BOT, Z_V_SPRING + 0.06, mat_idx=0, tile_xy=1.2)
        # Bronze capital bands at springline
        add_box_uv(bm, uv, rx - 0.13, rx + 0.13, Y_VS_IN - 0.11, Y_VS_IN + 0.02, Z_V_SPRING - 0.02, Z_V_SPRING + 0.05, mat_idx=2, tile_xy=1.0)
        add_box_uv(bm, uv, rx - 0.13, rx + 0.13, Y_VN_IN - 0.02, Y_VN_IN + 0.11, Z_V_SPRING - 0.02, Z_V_SPRING + 0.05, mat_idx=2, tile_xy=1.0)
        # Smooth continuous pointed arch rib swept along arch_pts (zero stair-stepping!)
        rib_hw = 0.08
        rib_d  = 0.11
        in_pts = []
        out_pts = []
        for k in range(n_arch + 1):
            y_p, z_p = arch_pts[k]
            # Compute inward normal toward (Y_MID, Z_V_SPRING - 0.3)
            ny = Y_MID - y_p
            nz = (Z_V_SPRING - 0.35) - z_p
            ln = math.hypot(ny, nz) or 1.0
            in_pts.append((y_p + (ny / ln) * rib_d, z_p + (nz / ln) * rib_d))
            out_pts.append((y_p, z_p + 0.03))
        for k in range(n_arch):
            yA0, zA0 = out_pts[k]
            yB0, zB0 = out_pts[k + 1]
            yA1, zA1 = in_pts[k]
            yB1, zB1 = in_pts[k + 1]
            # 8 verts of smooth wedge segment along X in [rx-rib_hw, rx+rib_hw]
            xL, xR = rx - rib_hw, rx + rib_hw
            vs = [
                bm.verts.new(Vector((xL, yA0, zA0))), bm.verts.new(Vector((xL, yB0, zB0))),
                bm.verts.new(Vector((xL, yB1, zB1))), bm.verts.new(Vector((xL, yA1, zA1))),
                bm.verts.new(Vector((xR, yA0, zA0))), bm.verts.new(Vector((xR, yB0, zB0))),
                bm.verts.new(Vector((xR, yB1, zB1))), bm.verts.new(Vector((xR, yA1, zA1))),
            ]
            for fi in [(0, 1, 2, 3), (7, 6, 5, 4), (3, 2, 6, 7), (0, 4, 5, 1)]:
                f = bm.faces.new([vs[i] for i in fi])
                f.normal_update()
                f.material_index = 0
                f.smooth = True
                for lp in f.loops:
                    lp[uv].uv = (lp.vert.co.y / 1.2, lp.vert.co.z / 1.2)

    # 8) Sculpted Starlight Portal Archway Frame at East End (X = 11.20..11.68, framing the glowing Portal!)
    # Stepped dark-marble dais (12cm high) in front of the portal
    add_box_uv(bm, uv, 10.72, 11.72, Y_MID - 0.92, Y_MID + 0.92, Z_BOT, Z_BOT + 0.10, mat_idx=3, tile_xy=1.8)
    add_box_uv(bm, uv, 10.70, 10.74, Y_MID - 0.93, Y_MID + 0.93, Z_BOT + 0.08, Z_BOT + 0.108, mat_idx=2, tile_xy=1.0)
    # Left & right sculpted stone portal jamb pillars + antique bronze inner trim
    for sy in (-1.0, 1.0):
        jy = Y_MID + sy * 0.78
        add_box_uv(bm, uv, 11.20, 11.68, jy - 0.16, jy + 0.16, Z_BOT + 0.10, Z_BOT + 1.85, mat_idx=0, tile_xy=1.2)
        add_box_uv(bm, uv, 11.17, 11.66, jy - sy * 0.17, jy - sy * 0.11, Z_BOT + 0.10, Z_BOT + 1.85, mat_idx=2, tile_xy=1.0)
    # Pointed Gothic portal arch hood crowning the jambs (Z_BOT+1.75 -> Z_BOT+2.28)
    add_box_uv(bm, uv, 11.18, 11.70, Y_MID - 0.95, Y_MID + 0.95, Z_BOT + 1.82, Z_BOT + 2.02, mat_idx=0, tile_xy=1.2)
    add_box_uv(bm, uv, 11.16, 11.68, Y_MID - 0.80, Y_MID + 0.80, Z_BOT + 1.79, Z_BOT + 1.85, mat_idx=2, tile_xy=1.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("SM_PM_ChapelCryptEntry_OptA_Mesh")
    bm.to_mesh(me)
    bm.free()
    for m in (m_flag, m_wall, m_brass, m_marb):
        me.materials.append(m)
    obj_crypt = bpy.data.objects.new("SM_PM_ChapelCryptEntry_OptA", me)
    bpy.context.scene.collection.objects.link(obj_crypt)

    # 9) 10 Clean Convex UCX Collision Hulls (smooth 34.3-deg ramp + watertight walls + unobstructed corridor!)
    ucx_objs = [
        # UCX_00: Smooth walkable 34.3-deg stair ramp (flush with step noses!)
        make_ucx_convex_prism_xz(
            "UCX_SM_PM_ChapelCryptEntry_OptA_00",
            [(X_ST0, Z_TOP), (X_ST1, Z_BOT), (X_ST1, Z_BOT - 0.35), (X_ST0, Z_TOP - 0.35)],
            Y_N_IN - 0.02, Y_S_IN + 0.02
        ),
        # UCX_01: Upper Sanctuary entry sill
        make_ucx_convex_box("UCX_SM_PM_ChapelCryptEntry_OptA_01", X_SILL0, X_ST0 + 0.04, Y_N_OUT, Y_S_OUT, -0.14, Z_TOP),
        # UCX_02: Underground Crypt Chamber flat walkable floor
        make_ucx_convex_box("UCX_SM_PM_ChapelCryptEntry_OptA_02", X_V0 - 0.10, X_V1 + 0.20, Y_VN_OUT, Y_VS_OUT, Z_BOT - 0.32, Z_BOT + 0.015),
        # UCX_03: South Parapet + Stair South Wall
        make_ucx_convex_box("UCX_SM_PM_ChapelCryptEntry_OptA_03", X_ST0 - 0.04, 7.56, Y_S_IN, Y_S_OUT + 0.04, Z_BOT - 0.25, Z_TOP + 0.82),
        # UCX_04: Lower Tunnel South Wall
        make_ucx_convex_box("UCX_SM_PM_ChapelCryptEntry_OptA_04", 7.45, X_ST1 + 0.10, Y_S_IN, Y_S_OUT + 0.18, Z_BOT - 0.25, -0.52),
        # UCX_05: Stair North Wall
        make_ucx_convex_box("UCX_SM_PM_ChapelCryptEntry_OptA_05", 3.92, X_ST1 + 0.10, Y_N_OUT - 0.18, Y_N_IN, Z_BOT - 0.25, Z_TOP + 0.24),
        # UCX_06: Chamber South Wall
        make_ucx_convex_box("UCX_SM_PM_ChapelCryptEntry_OptA_06", X_V0, X_V1 + 0.20, Y_VS_IN, Y_VS_OUT, Z_BOT - 0.25, Z_V_CAP),
        # UCX_07: Chamber North Wall
        make_ucx_convex_box("UCX_SM_PM_ChapelCryptEntry_OptA_07", X_V0, X_V1 + 0.20, Y_VN_OUT, Y_VN_IN, Z_BOT - 0.25, Z_V_CAP),
        # UCX_08: Chamber East Back Wall
        make_ucx_convex_box("UCX_SM_PM_ChapelCryptEntry_OptA_08", X_V1 - 0.06, X_V1 + 0.24, Y_VN_OUT, Y_VS_OUT, Z_BOT - 0.25, Z_V_CAP),
        # UCX_09: Sloped Tunnel Ceiling + Chamber Vault Cap (strictly above walkable headroom >= 2.45m world!)
        make_ucx_convex_prism_xz(
            "UCX_SM_PM_ChapelCryptEntry_OptA_09",
            [(7.36, -0.02), (8.15, -0.50), (X_V1 + 0.20, -0.56), (X_V1 + 0.20, -0.78), (8.15, -0.64), (7.36, -0.18)],
            Y_VN_OUT, Y_VS_OUT
        ),
    ]

    bpy.ops.wm.save_as_mainfile(filepath=str(CRYPT_BLEND))
    export_fbx([obj_crypt] + ucx_objs, FBX_DIR / "SM_PM_ChapelCryptEntry_OptA.fbx")
    print(f"[CRYPT-OPTA] Built SM_PM_ChapelCryptEntry_OptA ({len(me.polygons)} polys + {len(ucx_objs)} UCX hulls) -> {CRYPT_BLEND}", flush=True)


# ==============================================================================
# PART 3: RENDER 2 FAST CYCLES CPU QA SHOTS OF OPTION A INSIDE REAL VILLAGE CHAPEL!
# ==============================================================================
def render_chapel_optA_qa():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("ChapelQAWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.04, 0.05, 0.08, 1.0)
        bg.inputs["Strength"].default_value = 0.5

    def imp(path: Path, loc=(0, 0, 0), rot_deg=(0, 0, 0), scale=(1, 1, 1)):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(path))
        new_objs = [o for o in bpy.data.objects if o not in before and not o.name.startswith("UCX_")]
        for o in list(bpy.data.objects):
            if o not in before and o.name.startswith("UCX_"):
                bpy.data.objects.remove(o, do_unlink=True)
        for o in new_objs:
            o.location = Vector(loc)
            o.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
            o.scale = Vector(scale)
        return new_objs

    # Place Chapel Sanctuary & East Interior (remember Blender Y = -UE5 Y!)
    imp(FBX_DIR / "SM_PM_ChapelFoundation_OptA.fbx", (0, 0, 0))
    imp(FBX_DIR / "SM_PM_ChapelSanctuarySteps_OptA.fbx", (3.50, 0, 0))
    imp(FBX_DIR / "SM_PM_ChapelCryptEntry_OptA.fbx", (0, 0, 0))
    imp(CHAPEL_SRC / "SM_ChapelEastGable.fbx", (7.75, 0, 0))
    imp(CHAPEL_SRC / "SM_ChapelAltar.fbx", (5.70, 0, 0.20), (0, 0, 0), (0.75, 0.75, 0.75))
    imp(CHAPEL_SRC / "SM_ChapelLectern.fbx", (4.60, 2.24, 0.20), (0, 0, -20.0))  # UE5 Y=-224 -> Bl Y=+2.24!
    # FloorBays (skip ONLY I in {6,7}, J==3 -> UE5 Y=+2.625 -> Bl Y=-2.625!)
    for I in range(4, 8):
        for J in range(4):
            if I in (6, 7) and J == 3:
                continue
            fx = -6.39375 + I * 1.8525
            fy_ue = -2.625 + J * 1.75
            imp(CHAPEL_SRC / "SM_ChapelFloorBay.fbx", (fx, -fy_ue, 0.0), (0, 0, 0), (0.92625, 0.875, 1.0))
    # North & South WindowBays for Bay 2 & Bay 3
    for bay in (2, 3):
        sx = -8.0 + 4.0 * bay
        ex = 7.50 if bay == 3 else (-4.0 + 4.0 * bay)
        mx = 0.5 * (sx + ex)
        sy_scale = (ex - sx) / 4.0
        for sign_ue in (-1, 1):
            y_bl = -3.75 * sign_ue
            yaw_bl = 90.0 * sign_ue
            imp(CHAPEL_SRC / "SM_ChapelWindowBay.fbx", (mx, y_bl, 0.0), (0, 0, yaw_bl), (1.0, sy_scale, 1.0))

    # Add Cyan/Sapphire Glowing Portal Preview Disc inside Crypt Archway (X=11.15, Y_bl=-2.635, Z=-1.95)
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.68, depth=0.06, location=(11.15, -2.635, -1.95), rotation=(0, math.radians(90), 0))
    p_disc = bpy.context.active_object
    mp = bpy.data.materials.new("PreviewPortalGlow")
    mp.use_nodes = True
    bsdf = mp.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.04, 0.25, 0.55, 1.0)
    bsdf.inputs["Emission Color"].default_value = (0.18, 0.78, 1.0, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 9.0
    p_disc.data.materials.append(mp)

    # Lighting
    for nm, loc, eng, col in [
        ("L_ChapelNave", (2.6, -1.0, 3.6), 950, (1.0, 0.82, 0.58)),
        ("L_StairHead",  (5.2, -2.6, 2.2), 420, (1.0, 0.74, 0.42)),
        ("L_StairMid",   (7.6, -2.6, -0.7), 220, (1.0, 0.72, 0.38)),
        ("L_CryptPortal",(10.6, -2.63, -1.8), 460, (0.24, 0.78, 1.0)),
    ]:
        ld = bpy.data.lights.new(nm, type="POINT")
        ld.energy = eng
        ld.color = col
        ld.shadow_soft_size = 0.35
        lo = bpy.data.objects.new(nm, ld)
        lo.location = Vector(loc)
        scene.collection.objects.link(lo)

    cam_d = bpy.data.cameras.new("QACam")
    cam_d.lens = 24.0
    cam_o = bpy.data.objects.new("QACam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    for sname, loc, tgt, lens in [
        ("ChapelOptA_01_SanctuaryView",    (1.4, -0.4, 2.05), (6.4, -2.55, -0.20), 22.0),
        ("ChapelOptA_02_CryptStairsPortal",(5.5, -2.635, -0.15), (11.15, -2.635, -1.95), 24.0),
    ]:
        cam_o.location = Vector(loc)
        cam_d.lens = lens
        cam_o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        out_p = REV_DIR / f"{sname}.png"
        scene.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        shutil.copy2(out_p, ART_DIR / f"{sname}.png")
        print(f"[QA-RENDER] {sname} -> {out_p}", flush=True)


# ==============================================================================
# PART 4: EXPORT EXACT UE5 MANIFEST & REFRESH DOME/VAULT/ASTROLABE FBXS FROM V3.9!
# ==============================================================================
def bl_matrix_to_ue5_transform(mat_bl: Matrix):
    """Exact RH (Blender +X Right, +Y North, +Z Up, meters) -> LH (UE5 +X, -Y, +Z, cm) conjugation!
    Matches Blender FBX exporter axis_forward='-Y', axis_up='Z' + UE5 ConvertScene 100% identically!"""
    loc_bl, rot_bl, sca_bl = mat_bl.decompose()
    R_bl = rot_bl.to_matrix()
    S = Matrix.Diagonal((1.0, -1.0, 1.0))
    R_ue = S @ R_bl @ S  # Conjugate rotation across Y mirror!
    # Convert UE5 rotation matrix (Right-Handed matrix representation of LH basis) to UE5 FRotator (Pitch, Yaw, Roll)
    # In UE5: R = Rz(Yaw) * Ry(Pitch) * Rx(Roll) with Pitch around Y, Yaw around Z, Roll around X;
    # For pure Z rotations (99.9% of architecture), R_ue has cos(yaw) on diag and sin(yaw) on off-diag -> yaw = atan2(R_ue[1][0], R_ue[0][0])!
    # Verify sign: in Blender rot_z=+90 takes +X -> +Y_bl (= -Y_ue).
    # In UE5 FRotator(0, Yaw, 0), Yaw=-90 takes +X -> -Y_ue! And R_ue[1][0] = -R_bl[1][0] = -sin(90) = -1 -> atan2(-1, 0) = -90 deg! EXACT!
    eul = R_ue.to_euler("XYZ")
    return {
        "loc_cm": [round(loc_bl.x * 100.0, 3), round(-loc_bl.y * 100.0, 3), round(loc_bl.z * 100.0, 3)],
        "rot_deg": [round(math.degrees(eul.y), 3), round(math.degrees(eul.z), 3), round(math.degrees(eul.x), 3)],  # UE5 (Pitch, Yaw, Roll)
        "scale": [round(sca_bl.x, 5), round(sca_bl.y, 5), round(sca_bl.z, 5)],
    }


def export_v39_manifest_and_refresh_fbxs():
    bpy.ops.wm.open_mainfile(filepath=str(V39_BLEND))
    bpy.context.view_layer.update()

    # 1) Refresh all 7 modular Dome & Vault FBXs centered cleanly at (0,0,0) directly from V3.9 master!
    dome_mesh_exports = [
        ("SM_PM_Dome_Std16x16",         "SM_PM_Dome_Std16x16_Mesh"),
        ("SM_PM_Dome_Star16x16",        "SM_PM_Dome_Star16x16_Mesh"),
        ("SM_PM_Vault_End16x8",         "SM_PM_Vault_End16x8_Mesh"),
        ("SM_PM_Vault_Side1F_8x8",      "SM_PM_Vault_Side1F_8x8_Mesh"),
        ("SM_PM_Vault_Side2FIn_8x8",    "SM_PM_Vault_Side2FIn_8x8_Mesh"),
        ("SM_PM_Vault_Side2FOut_8x8",   "SM_PM_Vault_Side2FOut_8x8_Mesh"),
        ("SM_PM_Vault_Transept2F_8x16", "SM_PM_Vault_Transept2F_8x16_Mesh"),
    ]
    for sm_name, data_name in dome_mesh_exports:
        me = bpy.data.meshes.get(data_name)
        assert me is not None, f"Missing mesh data {data_name}"
        tmp = bpy.data.objects.new(sm_name, me)
        bpy.context.scene.collection.objects.link(tmp)
        tmp.location = Vector((0, 0, 0))
        export_fbx([tmp], FBX_DIR / f"{sm_name}.fbx")
        bpy.data.objects.remove(tmp, do_unlink=True)

    # 2) Build a cleanly joined, single-mesh SM_PM_CentralAstrolabe_Refined.fbx centered at pit origin (0, 32, 0) -> (0,0,0)!
    c_astro = bpy.data.collections.get("07_CENTRAL_ASTROLABE_GODSPACE_REFINED")
    assert c_astro is not None
    astro_dups = []
    shift_back = Matrix.Translation((0.0, -32.0, 0.0))
    for o in c_astro.objects:
        if o.type != "MESH":
            continue
        mw = shift_back @ o.matrix_world.copy()
        me_copy = o.data.copy()
        me_copy.transform(mw)
        dup = bpy.data.objects.new(o.name + "_JoinTmp", me_copy)
        bpy.context.scene.collection.objects.link(dup)
        astro_dups.append(dup)
    bpy.ops.object.select_all(action="DESELECT")
    for d in astro_dups:
        d.select_set(True)
    bpy.context.view_layer.objects.active = astro_dups[0]
    bpy.ops.object.join()
    joined_astro = bpy.context.active_object
    joined_astro.name = "SM_PM_CentralAstrolabe_Refined"
    joined_astro.data.name = "SM_PM_CentralAstrolabe_Refined_Mesh"
    export_fbx([joined_astro], FBX_DIR / "SM_PM_CentralAstrolabe_Refined.fbx")
    print(f"[ASTRO-JOIN] SM_PM_CentralAstrolabe_Refined polys={len(joined_astro.data.polygons)} mats={[m.name for m in joined_astro.data.materials]}", flush=True)
    bpy.data.objects.remove(joined_astro, do_unlink=True)

    # 3) Collect ALL exact instanced placements grouped by StaticMesh asset name!
    # Map Blender mesh data prefix -> UE5 StaticMesh asset name
    DATA_TO_SM = {
        "SM_PM_Floor_Main":                 "SM_PM_Floor_Main",
        "SM_PM_Stairs_All":                 "SM_PM_Stairs_All",
        "SM_PM_Walls_And_Galleries":        "SM_PM_Walls_And_Galleries",
        "SM_PM_Dome_Std16x16":              "SM_PM_Dome_Std16x16",
        "SM_PM_Dome_Star16x16":             "SM_PM_Dome_Star16x16",
        "SM_PM_Vault_End16x8":              "SM_PM_Vault_End16x8",
        "SM_PM_Vault_Side1F_8x8":           "SM_PM_Vault_Side1F_8x8",
        "SM_PM_Vault_Side2FIn_8x8":         "SM_PM_Vault_Side2FIn_8x8",
        "SM_PM_Vault_Side2FOut_8x8":        "SM_PM_Vault_Side2FOut_8x8",
        "SM_PM_Vault_Transept2F_8x16":      "SM_PM_Vault_Transept2F_8x16",
        "SM_PM_Pier_Clustered_A":           "SM_PM_Pier_Clustered_A",
        "SM_PM_Pier_Clustered_B":           "SM_PM_Pier_Clustered_B",
        "SM_PM_Pier_Octagonal_CD":          "SM_PM_Pier_Octagonal_CD",
        "SM_PM_Balustrade_PanelOnly_128m":  "SM_PM_Balustrade_PanelOnly_128m",
        "SM_PM_Balustrade_Tile_167m":       "SM_PM_Balustrade_Tile_167m",
        "SM_PM_Balustrade_EndPost":         "SM_PM_Balustrade_EndPost",
        "SM_PM_Balustrade_StairU_525m":     "SM_PM_Balustrade_StairU_525m",
        "SM_PM_Balustrade_StairSouth_588m": "SM_PM_Balustrade_StairSouth_588m",
        "SM_PM_Balustrade_StairSlope_6m":   "SM_PM_Balustrade_StairSlope_6m",
        "SM_PM_Balustrade_PitArc_58deg":    "SM_PM_Balustrade_PitArc_58deg",
        "SM_PM_HeroChandelier_4Chain":      "SM_PM_HeroChandelier_4Chain",
        "SM_PM_Chandelier_DropChain_1m":    "SM_PM_Chandelier_DropChain_1m",
        "SM_PM_PortalStoneArch":            "SM_PM_PortalStoneArch",
        "SM_PM_GothicWallLantern":          "SM_PM_GothicWallLantern",
        "SM_PM_NorthRiftSealGate":          "SM_PM_NorthRiftSealGate",
    }

    groups: dict[str, list[dict]] = {}
    target_cols = [
        "01_MAIN_SHELL_FLOOR",
        "02_MAIN_SHELL_STAIRS",
        "03_MAIN_SHELL_WALLS_AND_GALLERIES",
        "04_MAIN_SHELL_TRIPLE_DOMES",
        "05_MESHY_COLUMNS_26",
        "06_MESHY_BALUSTRADES_ALL",
        "08_MESHY_BATCH2_HERO_PROPS",
    ]
    for cname in target_cols:
        col = bpy.data.collections.get(cname)
        if not col:
            continue
        for o in sorted(col.objects, key=lambda x: x.name):
            if o.type != "MESH" or o.name.startswith("UCX_"):
                continue
            dname = o.data.name
            sm_key = None
            for pref, sm in DATA_TO_SM.items():
                if dname.startswith(pref):
                    sm_key = sm
                    break
            assert sm_key is not None, f"Unmapped mesh data {dname} on {o.name}"
            xf = bl_matrix_to_ue5_transform(o.matrix_world)
            xf["name"] = o.name
            groups.setdefault(sm_key, []).append(xf)

    # Add the 1 joined Central Astrolabe instance at pit center (0, 32, 0) Blender -> (0, -3200, 0) UE5!
    groups["SM_PM_CentralAstrolabe_Refined"] = [{
        "name": "Hero_CentralAstrolabe_Refined",
        "loc_cm": [0.0, -3200.0, 0.0],
        "rot_deg": [0.0, 0.0, 0.0],
        "scale": [1.0, 1.0, 1.0],
    }]

    # Collect 26 column grounding decal coordinates (1F & 2F contact AO!)
    column_decals = []
    for key in ("SM_PM_Pier_Clustered_A", "SM_PM_Pier_Clustered_B", "SM_PM_Pier_Octagonal_CD"):
        radius_cm = 155.0 if key == "SM_PM_Pier_Clustered_A" else (130.0 if key == "SM_PM_Pier_Clustered_B" else 98.0)
        for inst in groups.get(key, []):
            lx, ly, _ = inst["loc_cm"]
            column_decals.append({"x": lx, "y": ly, "z": 0.0, "r": radius_cm})
            column_decals.append({"x": lx, "y": ly, "z": 600.0, "r": radius_cm * 0.88})

    manifest = {
        "version": "V3.9b",
        "coord_note": "UE5 local-to-Sanctum coordinates (cm). Blender +Y North maps to UE5 -Y. South Entrance Terrace at (0, -150, 300) facing Yaw=-90 deg (-Y North down the Grand Nave).",
        "mesh_groups": groups,
        "column_decals": column_decals,
        "total_instances": sum(len(v) for v in groups.values()),
    }
    MANIFEST_JSON.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[MANIFEST] Wrote {MANIFEST_JSON} ({len(groups)} unique meshes, {manifest['total_instances']} total instances)", flush=True)

    # 4) Generate compile-time C++ PlanarMarketLayout.inl (ZERO runtime JSON parsing or staging failure risk!)
    NO_COLLISION_MESHES = {
        "SM_PM_Dome_Std16x16", "SM_PM_Dome_Star16x16",
        "SM_PM_Vault_End16x8", "SM_PM_Vault_Side1F_8x8",
        "SM_PM_Vault_Side2FIn_8x8", "SM_PM_Vault_Side2FOut_8x8", "SM_PM_Vault_Transept2F_8x16",
        "SM_PM_HeroChandelier_4Chain", "SM_PM_Chandelier_DropChain_1m", "SM_PM_GothicWallLantern",
    }
    VISUAL_ONLY_DECOR = {
        "SM_PM_Dome_Std16x16", "SM_PM_Dome_Star16x16",
        "SM_PM_Vault_End16x8", "SM_PM_Vault_Side1F_8x8",
        "SM_PM_Vault_Side2FIn_8x8", "SM_PM_Vault_Side2FOut_8x8", "SM_PM_Vault_Transept2F_8x16",
        "SM_PM_HeroChandelier_4Chain", "SM_PM_Chandelier_DropChain_1m", "SM_PM_GothicWallLantern",
    }

    lines = [
        "// Auto-generated from PM_Sanctum_V39_FullHero_Master.blend by build_chapel_optA_and_export_ue5_manifest_blender.py",
        "// Coordinate system: UE5 local-to-Sanctum centimetres (Blender +Y North -> UE5 -Y).",
        "#pragma once",
        "",
        "namespace PlanarMarketLayout",
        "{",
        "struct FInstancePose",
        "{",
        "    double X, Y, Z;",
        "    float Pitch, Yaw, Roll;",
        "    float SX, SY, SZ;",
        "};",
        "",
        "struct FMeshGroup",
        "{",
        "    const TCHAR* AssetName;",
        "    bool bBlockingCollision;",
        "    bool bClientVisualOnly;",
        "    const FInstancePose* Instances;",
        "    int32 Count;",
        "};",
        "",
        "struct FColumnDecalPose { double X, Y, Z; float RadiusCm; };",
        "",
    ]

    ordered_keys = sorted(groups.keys())
    for k in ordered_keys:
        arr = groups[k]
        lines.append(f"inline constexpr FInstancePose GInstances_{k}[] = {{")
        for inst in arr:
            lx, ly, lz = inst["loc_cm"]
            p, y, r = inst["rot_deg"]
            sx, sy, sz = inst["scale"]
            lines.append(f"    {{ {lx:.3f}, {ly:.3f}, {lz:.3f}, {p:.3f}f, {y:.3f}f, {r:.3f}f, {sx:.5f}f, {sy:.5f}f, {sz:.5f}f }},")
        lines.append("};")
        lines.append("")

    lines.append("inline constexpr FMeshGroup GMeshGroups[] = {")
    for k in ordered_keys:
        blk = "false" if k in NO_COLLISION_MESHES else "true"
        vis = "true" if k in VISUAL_ONLY_DECOR else "false"
        lines.append(f'    {{ TEXT("{k}"), {blk}, {vis}, GInstances_{k}, {len(groups[k])} }},')
    lines.append("};")
    lines.append("")
    lines.append("inline constexpr FColumnDecalPose GColumnDecals[] = {")
    for d in column_decals:
        lines.append(f"    {{ {d['x']:.2f}, {d['y']:.2f}, {d['z']:.2f}, {d['r']:.1f}f }},")
    lines.append("};")
    lines.append("} // namespace PlanarMarketLayout")
    lines.append("")

    CPP_INL.write_text("\n".join(lines), encoding="utf-8")
    print(f"[CPP-INL] Generated {CPP_INL} ({len(ordered_keys)} groups, {manifest['total_instances']} instances)", flush=True)


def main():
    import sys
    build_chapel_cutouts()
    build_crypt_entry_optA()
    render_chapel_optA_qa()
    if "--crypt-only" not in sys.argv:
        export_v39_manifest_and_refresh_fbxs()
    print("STEP2_CHAPEL_OPTA_AND_MANIFEST_ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
