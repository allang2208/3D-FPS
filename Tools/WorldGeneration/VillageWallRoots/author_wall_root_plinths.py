"""Author Chapel-matched 6-piece stepped cut-stone wall-root plinth kit in Blender 5.1.

Matches OldChapel's SM_ChapelFoundation (Tools/WorldGeneration/OldChapel/author_kit.py):
  - Two stepped bonded courses of dressed, corner-clipped, top-beveled cut limestone blocks
  - Recessed mortar bed behind stones (zero see-through cracks on any wall or slope)
  - Deep buried skirt (Z down to -58..-64 cm) so sloped terrain never exposes a floating gap
  - Exact UV0 'SurfaceMetres' (1 / 90 cm) + UV1 'SoilContact' (U = max(0, (Z + 2) / 100))
    calibrated directly to M_ChapelFooting's SoilLine shader!
  - Zero new textures: uses resident M_ChapelFooting + MI_Main_Mortar_00A.

Meshes produced (UE cm, exported to F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/VillageWallRoots/FBX/):
  1. SM_VillagePlinthBay       - 200 cm building wall run (+Y inward into wall, -Y outward projecting)
  2. SM_VillagePlinthCorner    - 90-deg exterior building corner quoin block (wraps -X and -Y outward faces)
  3. SM_VillagePlinthLowWall   - 300 cm double-sided stepped stone footing for low perimeter walls
  4. SM_VillagePlinthPier      - 4-sided stepped stone footing collar for low perimeter piers
  5. SM_VillagePlinthHighWall  - 300 cm double-sided medieval castle-grade plinth for high curtain walls
  6. SM_VillagePlinthHighCorner - 45-deg mitered double-sided stepped plinth for SM_HighWallCorner
"""
import json
import math
import random
from pathlib import Path

import bpy
import bmesh

OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\VillageWallRoots\FBX")
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\VillageWallRoots\Pass20261129")
OUT_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR.mkdir(parents=True, exist_ok=True)


class PlinthBuilder:
    def __init__(self, seed: int):
        self.rng = random.Random(seed)
        self.verts = []
        self.faces = []
        self.slots = []

    def solid(self, points_cm, rings, mat: str):
        start = len(self.verts)
        # Convert UE cm (X, Y, Z) -> Blender m (X/100, -Y/100, Z/100) matching OldChapel/author_kit.py!
        self.verts.extend((x * 0.01, -y * 0.01, z * 0.01) for x, y, z in points_cm)
        for ring in rings:
            self.faces.append(tuple(start + i for i in ring))
            self.slots.append(mat)

    def block(self, x0, x1, y0, y1, z0, z1, mat="Mortar"):
        x0, x1 = sorted((x0, x1))
        y0, y1 = sorted((y0, y1))
        z0, z1 = sorted((z0, z1))
        lower = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)]
        upper = [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        rings = [
            [3, 2, 1, 0],
            [4, 5, 6, 7],
            [0, 1, 5, 4],
            [1, 2, 6, 5],
            [2, 3, 7, 6],
            [3, 0, 4, 7],
        ]
        self.solid(lower + upper, rings, mat)

    def footing_stone(self, x0, x1, y0, y1, base, top, mat="Footing"):
        """Exact clipped-corner, arris-beveled cut footing stone matching SM_ChapelFoundation."""
        x0, x1 = sorted((x0, x1))
        y0, y1 = sorted((y0, y1))
        sx, sy = x1 - x0, y1 - y0
        max_cut = min(sx * 0.22, sy * 0.22, 4.6)
        cuts = [self.rng.uniform(min(1.8, max_cut * 0.6), max_cut) for _ in range(4)]
        lip = min(self.rng.uniform(1.1, 1.75), sx * 0.12, sy * 0.12)

        def ring(inset, z):
            l, r, b, t = x0 + inset, x1 - inset, y0 + inset, y1 - inset
            a, c, d, e = [min(k, (r - l) * 0.28, (t - b) * 0.28) for k in cuts]
            return [
                (l + a, b, z), (r - c, b, z), (r, b + c, z), (r, t - d, z),
                (r - d, t, z), (l + e, t, z), (l, t - e, z), (l, b + a, z),
            ]

        rings = [ring(0.7, base), ring(0.0, base + 1.8), ring(0.0, top - 2.2), ring(lip, top)]
        walls = [tuple(reversed(range(8))), tuple(range(24, 32))]
        for row in (0, 8, 16):
            walls.extend((row + i, row + (i + 1) % 8, row + (i + 1) % 8 + 8, row + i + 8) for i in range(8))
        self.solid(sum(rings, []), walls, mat)

    def stone_course_x(self, start, end, y_outer, y_inner, base, top, nominal_len=54.0, snap_ends=False):
        span = end - start
        count = max(1, round(span / nominal_len))
        joints = [start]
        for i in range(1, count):
            j = start + span * i / count + self.rng.uniform(-7.0, 7.0)
            joints.append(j)
        joints.append(end)
        for idx, (a, b) in enumerate(zip(joints, joints[1:])):
            gap_l = 0.15 if (snap_ends and idx == 0) else 0.42
            gap_r = 0.15 if (snap_ends and idx == len(joints) - 2) else 0.42
            edge = y_outer + self.rng.uniform(-0.9, 0.9)
            self.footing_stone(a + gap_l, b - gap_r, edge, y_inner, base, top + self.rng.uniform(-0.45, 0.35))

    def finish_export(self, name: str, soil_offset_m: float = 0.02):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.verts, [], self.faces)
        mesh.update()
        unique = list(dict.fromkeys(self.slots))
        for m in unique:
            mat = bpy.data.materials.get(m) or bpy.data.materials.new(m)
            mat.use_nodes = True
            bsdf = mat.node_tree.nodes.get("Principled BSDF")
            if bsdf:
                bsdf.inputs["Base Color"].default_value = (0.46, 0.41, 0.34, 1.0) if m == "Footing" else (0.28, 0.25, 0.21, 1.0)
                bsdf.inputs["Roughness"].default_value = 0.85
            mesh.materials.append(mat)
        for f, m in zip(mesh.polygons, self.slots):
            f.material_index = unique.index(m)

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method="BEAUTY", ngon_method="EAR_CLIP")
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        # UV0: SurfaceMetres (1 / 0.90 m matching SM_ChapelFoundation's M_ChapelFooting!)
        uv0 = mesh.uv_layers.new(name="SurfaceMetres")
        for f in mesh.polygons:
            n = f.normal
            axis = max(range(3), key=lambda i: abs(n[i]))
            for li in f.loop_indices:
                x, y, z = mesh.vertices[mesh.loops[li].vertex_index].co
                u, v = (y, z) if axis == 0 else ((x, z) if axis == 1 else (x, y))
                uv0.data[li].uv = (u / 0.90 + 0.13, v / 0.90 + 0.41)

        # UV1: SoilContact (U = height above ground in metres, so M_ChapelFooting SoilLine hits Z = 0..14 cm!)
        uv1 = mesh.uv_layers.new(name="SoilContact")
        for li, loop in enumerate(mesh.loops):
            z_m = mesh.vertices[loop.vertex_index].co.z
            uv1.data[li].uv = (max(0.0, z_m + soil_offset_m), 0.0)

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj

        fbx_path = OUT_DIR / f"{name}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_path),
            use_selection=True,
            object_types={"MESH"},
            axis_forward="-Y",
            axis_up="Z",
            mesh_smooth_type="FACE",
            use_tspace=True,
            bake_anim=False,
            add_leaf_bones=False,
        )
        xs = [v.co.x * 100.0 for v in mesh.vertices]
        ys = [-v.co.y * 100.0 for v in mesh.vertices]
        zs = [v.co.z * 100.0 for v in mesh.vertices]
        return {
            "name": name,
            "fbx": str(fbx_path),
            "triangles": len(mesh.polygons),
            "materials": unique,
            "bounds_cm_min": [round(min(xs), 1), round(min(ys), 1), round(min(zs), 1)],
            "bounds_cm_max": [round(max(xs), 1), round(max(ys), 1), round(max(zs), 1)],
        }


def build_building_bay():
    """200 cm building wall plinth bay. Wall face at Y=0, projects outward to -Y (-17 lower, -11 upper)."""
    b = PlinthBuilder(261101)
    # Recessed mortar bed keeps joints sealed and embeds +10 cm into the host wall
    b.block(-99.8, 99.8, -10.0, 12.0, -58.0, 27.5, "Mortar")
    # Lower stepped course: Z in [-58 .. +13 cm], projects -17.5 cm outward
    b.stone_course_x(-100.0, 100.0, -17.5, 10.0, -58.0, 13.0, nominal_len=50.0, snap_ends=True)
    # Upper stepped course: Z in [+12.4 .. +28.5 cm], steps in to -11.5 cm outward (running bond offset!)
    b.stone_course_x(-100.0, 100.0, -11.5, 10.0, 12.4, 28.5, nominal_len=66.0, snap_ends=True)
    return b.finish_export("SM_VillagePlinthBay", soil_offset_m=0.015)


def build_building_corner():
    """90-deg exterior building corner quoin footing. Corner vertex at (0,0); outward faces along -X and -Y."""
    b = PlinthBuilder(261102)
    # L-shaped mortar bed matching the two stone return arms (max +11.5 cm normal depth into either wall,
    # matching SM_VillagePlinthBay so thin 19-24 cm timber/shop walls never get corner mortar bleed!)
    b.block(-10.0, 28.0, -10.0, 11.5, -58.0, 27.5, "Mortar")
    b.block(-10.0, 11.5, 11.0, 28.0, -58.0, 27.5, "Mortar")
    # Lower course wraps corner cleanly (long stone along X + return stone along Y)
    b.footing_stone(-18.2, 34.0, -18.2, 12.0, -58.0, 13.2)
    b.footing_stone(-18.2, 12.0, 11.4, 34.0, -58.0, 13.0)
    # Upper stepped course alternates the bond (long stone along Y + return along X!)
    b.footing_stone(-12.2, 12.0, -12.2, 34.0, 12.6, 28.8)
    b.footing_stone(11.4, 34.0, -12.2, 12.0, 12.6, 28.6)
    return b.finish_export("SM_VillagePlinthCorner", soil_offset_m=0.015)


def build_low_wall_plinth():
    """300 cm double-sided stepped stone footing for low village perimeter walls (wall half-thickness ~31 cm)."""
    b = PlinthBuilder(261103)
    b.block(-149.8, 149.8, -32.0, 32.0, -60.0, 25.0, "Mortar")
    for side in (-1.0, 1.0):
        # Lower course projects to +-45 cm, Z in [-60 .. +12.5 cm]
        b.stone_course_x(-150.0, 150.0, side * 45.0, side * 24.0, -60.0, 12.5, nominal_len=60.0, snap_ends=True)
        # Upper stepped course projects to +-38 cm, Z in [+12 .. +26.5 cm]
        b.stone_course_x(-150.0, 150.0, side * 38.0, side * 24.0, 12.0, 26.5, nominal_len=75.0, snap_ends=True)
    return b.finish_export("SM_VillagePlinthLowWall", soil_offset_m=0.015)


def build_pier_plinth():
    """4-sided stepped stone footing collar for low perimeter piers (pier half-size ~36 cm)."""
    b = PlinthBuilder(261104)
    b.block(-39.0, 39.0, -39.0, 39.0, -60.0, 27.5, "Mortar")
    # Lower stepped course (outer +-52 cm)
    b.footing_stone(-52.0, 52.0, -52.0, -28.0, -60.0, 13.5)
    b.footing_stone(-52.0, 52.0, 28.0, 52.0, -60.0, 13.5)
    b.footing_stone(-52.0, -28.0, -28.5, 28.5, -60.0, 13.2)
    b.footing_stone(28.0, 52.0, -28.5, 28.5, -60.0, 13.2)
    # Upper stepped course (outer +-45 cm, rotated bond!)
    b.footing_stone(-45.0, -24.0, -45.0, 45.0, 13.0, 28.8)
    b.footing_stone(24.0, 45.0, -45.0, 45.0, 13.0, 28.8)
    b.footing_stone(-24.5, 24.5, -45.0, -24.0, 13.0, 28.5)
    b.footing_stone(-24.5, 24.5, 24.0, 45.0, 13.0, 28.5)
    return b.finish_export("SM_VillagePlinthPier", soil_offset_m=0.015)


def build_high_wall_plinth():
    """300 cm double-sided castle-grade stepped stone plinth for SM_HighWall (outer Y=-100, inner Y=+166)."""
    b = PlinthBuilder(261105)
    # Two independent stepped skirts hugging outer face (-100) and inner face (+166), deep buried to -64 cm
    # Outer face (-Y): lower -119..-90, upper -111..-90
    b.block(-149.8, 149.8, -110.0, -90.0, -64.0, 34.0, "Mortar")
    b.stone_course_x(-150.0, 150.0, -119.0, -90.0, -64.0, 16.5, nominal_len=60.0, snap_ends=True)
    b.stone_course_x(-150.0, 150.0, -111.0, -90.0, 15.8, 36.0, nominal_len=75.0, snap_ends=True)
    # Inner village-facing face (+Y): lower +156..+185, upper +156..+177
    b.block(-149.8, 149.8, 156.0, 176.0, -64.0, 34.0, "Mortar")
    b.stone_course_x(-150.0, 150.0, 185.0, 156.0, -64.0, 16.5, nominal_len=60.0, snap_ends=True)
    b.stone_course_x(-150.0, 150.0, 177.0, 156.0, 15.8, 36.0, nominal_len=75.0, snap_ends=True)
    return b.finish_export("SM_VillagePlinthHighWall", soil_offset_m=0.015)


def build_high_corner_plinth():
    """45-deg mitered double-sided stepped stone plinth matching SM_HighWallCorner (setback=100, wall_inset=67)."""
    b = PlinthBuilder(261106)
    setback = 100.0
    wall_inset = 67.0
    c45 = math.sqrt(0.5)
    s45 = math.sqrt(0.5)
    k = math.tan(math.pi / 8.0)

    def p_in(t, w, z):
        return (t, wall_inset + w, z)

    def p_mid(w, z):
        d = wall_inset + w
        return (-k * d, d, z)

    def p_out(t, w, z):
        d = wall_inset + w
        return (t * c45 - d * s45, t * s45 + d * c45, z)

    def add_miter_course(w_lo, w_hi, z0, z1, bevel=1.4, mat="Footing"):
        # Build beveled 4-ring mitered stone tube along incoming -> miter -> outgoing
        def ring_at(fn):
            pts = [
                fn(w_lo + 0.5, z0), fn(w_hi - 0.5, z0),
                fn(w_hi, z0 + 1.8), fn(w_hi, z1 - 2.2),
                fn(w_hi - bevel, z1), fn(w_lo + bevel, z1),
                fn(w_lo, z1 - 2.2), fn(w_lo, z0 + 1.8),
            ]
            return pts

        r_in = ring_at(lambda w, z: p_in(-setback, w, z))
        r_mid = ring_at(lambda w, z: p_mid(w, z))
        r_out = ring_at(lambda w, z: p_out(setback, w, z))
        n = len(r_in)
        all_pts = r_in + r_mid + r_out
        rings = []
        # Incoming -> mid
        for i in range(n):
            j = (i + 1) % n
            rings.append((i, j, n + j, n + i))
        # Mid -> outgoing
        for i in range(n):
            j = (i + 1) % n
            rings.append((n + i, n + j, 2 * n + j, 2 * n + i))
        # End caps
        rings.append(tuple(reversed(range(n))))
        rings.append(tuple(range(2 * n, 3 * n)))
        b.solid(all_pts, rings, mat)

    # Outer mitered stepped plinth (-Y side of corner)
    add_miter_course(-119.0, -90.0, -64.0, 16.5, bevel=1.5, mat="Footing")
    add_miter_course(-111.0, -90.0, 15.8, 36.0, bevel=1.5, mat="Footing")
    # Inner mitered stepped plinth (+Y village side of corner)
    add_miter_course(156.0, 185.0, -64.0, 16.5, bevel=1.5, mat="Footing")
    add_miter_course(156.0, 177.0, 15.8, 36.0, bevel=1.5, mat="Footing")
    return b.finish_export("SM_VillagePlinthHighCorner", soil_offset_m=0.015)


def main():
    manifest = {
        "kit": "VillageWallRootPlinths20261129",
        "meshes": [
            build_building_bay(),
            build_building_corner(),
            build_low_wall_plinth(),
            build_pier_plinth(),
            build_high_wall_plinth(),
            build_high_corner_plinth(),
        ],
    }
    (OUT_DIR / "plinth-kit-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("PLINTH_KIT_BUILT:", json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
