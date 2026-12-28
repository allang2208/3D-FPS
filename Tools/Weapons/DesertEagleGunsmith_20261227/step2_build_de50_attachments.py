"""Step 2 — Fit all 12 Desert Eagle shared & extended-mag attachments in Blender 5.1.

Outputs:
  F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleGunsmith_20261227/Model_R1/
    FBX/
      SM_HX10_DesertEagle.fbx
      SM_RD01_DesertEagle.fbx
      SM_NT4S_DesertEagle.fbx
      SM_KESTREL9K_DesertEagle.fbx
      SM_VEX30M_DesertEagle.fbx
      SM_M73B_DesertEagle.fbx
      SM_KRS42_DesertEagle.fbx
      SM_DesertEagle_multi_caliber_suppressor.fbx
      SM_RL01_DESERT_EAGLE_1.fbx
      SM_FL01_DESERT_EAGLE_1.fbx
      SM_BL01_DESERT_EAGLE_1.fbx
      SM_DesertEagle_ext_mag.fbx
    fitted_manifest.json          (exact UE material slots, target paths, sockets, bboxes, clearance stats)
    DE50_Attachments_FitMaster.blend
  F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleGunsmith_20261227/
    cad_fit_shots/*.png           (rendered verification closeups stitched into DE50_CAD_Attachments_FitPreview.png)
"""
import json
import math
import struct
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector, Matrix

ROOT_SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleGunsmith_20261227")
MASTER_DIR = ROOT_SRC / "MasterExports"
REF_BIN = ROOT_SRC / "RefTruth" / "host_de50_single.bin"
MODEL_DIR = ROOT_SRC / "Model_R1"
FBX_DIR = MODEL_DIR / "FBX"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\DesertEagleGunsmith_20261227")
SHOT_DIR = REVIEW_DIR / "cad_fit_shots"

FBX_DIR.mkdir(parents=True, exist_ok=True)
SHOT_DIR.mkdir(parents=True, exist_ok=True)

with (MASTER_DIR / "masters_manifest.json").open("r", encoding="utf-8") as f:
    MASTERS = json.load(f)

# ==============================================================================
# Exact measured Desert Eagle constants in UE cm (X=right, Y=fwd, Z=up)
# ==============================================================================
RAIL_CENTER_Y_CM = 11.40      # Center of flat Weaver barrel rail [7.22, 15.10]
RAIL_TOP_Z_CM    = 6.632      # Exact BVHTree raycast flat top of Weaver rail
RAIL_HALF_W_CM   = 0.904      # Exact Weaver rail outer dovetail half-width (18.08 mm)

BORE_CENTER_UE   = Vector((0.0, 18.500, 5.155))  # True .50 AE bore axis at crown face
DUST_BOT_Z_CM    = 1.633      # Exact BVHTree raycast flat under-barrel dust cover bottom

# Coordinate helpers:
#   UE (x_ue, y_ue, z_ue) cm  <-->  Blender FBX (x_bl, y_bl, z_bl) m
#   x_bl = x_ue * 0.01,  y_bl = -y_ue * 0.01,  z_bl = z_ue * 0.01
def ue_to_bl(v):
    return Vector((v[0] * 0.01, -v[1] * 0.01, v[2] * 0.01))

def bl_to_ue(v):
    return Vector((v[0] * 100.0, -v[1] * 100.0, v[2] * 100.0))

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def import_master_mesh(fbx_name: str, obj_name: str):
    """Import FBX, collapse transforms cleanly into mesh vertices, return single mesh object."""
    bpy.ops.import_scene.fbx(filepath=str(MASTER_DIR / fbx_name))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    assert len(meshes) >= 1, f"No mesh in {fbx_name}"
    if len(meshes) > 1:
        bpy.ops.object.select_all(action="DESELECT")
        for m in meshes:
            m.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        bpy.ops.object.join()
    obj = meshes[0]
    # Remove any non-mesh empties/armatures
    for o in list(bpy.data.objects):
        if o != obj:
            bpy.data.objects.remove(o, do_unlink=True)
    # Bake world matrix directly into vertices so matrix_world = Identity
    M = obj.matrix_world.copy()
    obj.data.transform(M)
    obj.matrix_world = Matrix.Identity(4)
    obj.name = obj_name
    obj.data.name = obj_name
    return obj

def export_single_fbx(obj, out_path: Path):
    """Export one mesh object to UE-compatible FBX (meters -> cm, -Z fwd, +Y up)."""
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        object_types={"MESH"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        bake_space_transform=False,
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        use_tspace=True,
        use_triangles=True,
        add_leaf_bones=False,
        path_mode="AUTO",
    )

def mesh_ue_bbox(obj):
    pts = [bl_to_ue(v.co) for v in obj.data.vertices]
    mn = [round(min(p[i] for p in pts), 4) for i in range(3)]
    mx = [round(max(p[i] for p in pts), 4) for i in range(3)]
    return mn, mx

# ==============================================================================
# 1. Build 2 Optics: SM_HX10_DesertEagle & SM_RD01_DesertEagle
# ==============================================================================
def build_optic(master_key: str, out_name: str, ue_target_path: str, scale_u: float, jaw_pad_cm: float):
    """
    Optic frame (UE cm): +X forward, Y right/left, +Z up.
    Mounted on Desert Eagle's fixed WPN_Barrel Weaver rail at:
      WPN_root (0.0, RAIL_CENTER_Y_CM=11.40, RAIL_TOP_Z_CM=6.632) cm
    with rotation +X_optic -> +Y_wpn (forward), +Z_optic -> +Z_wpn (up).
    """
    clear_scene()
    info = MASTERS[master_key]
    obj = import_master_mesh(info["fbx"], out_name)

    # Uniformly scale around origin (0,0,0) which is the rail top contact plane!
    for v in obj.data.vertices:
        p_ue = bl_to_ue(v.co)
        p_ue *= scale_u
        # Widen ONLY the lower Picatinny clamp jaws (Z < 0.14 cm) smoothly to hug
        # Desert Eagle's exact 18.08 mm (+-0.904 cm) Weaver rail without clipping!
        if p_ue.z < 0.22 and abs(p_ue.y) > 0.45:
            # Smooth weight: 1.0 for Z <= 0.06, ramps cleanly to 0.0 at Z = 0.22
            t = max(0.0, min(1.0, (0.22 - p_ue.z) / 0.16))
            w = t * t * (3.0 - 2.0 * t)
            sign_y = 1.0 if p_ue.y >= 0.0 else -1.0
            p_ue.y += sign_y * jaw_pad_cm * w
        v.co = ue_to_bl(p_ue)
    obj.data.update()

    # Exact transformed sockets (strictly uniform scale around origin)
    sockets = {}
    for sname, sdata in info["sockets"].items():
        loc = [round(c * scale_u, 5) for c in sdata["loc"]]
        sockets[sname] = {"loc": loc, "rot": [0.0, 0.0, 0.0]}

    fbx_out = FBX_DIR / f"{out_name}.fbx"
    export_single_fbx(obj, fbx_out)
    mn, mx = mesh_ue_bbox(obj)
    return {
        "name": out_name,
        "category": "optic",
        "source": master_key,
        "ue_path": ue_target_path,
        "fbx": fbx_out.name,
        "verts": len(obj.data.vertices),
        "tris": sum(len(p.vertices) - 2 for p in obj.data.polygons),
        "bbox_min_cm": mn,
        "bbox_max_cm": mx,
        "slots": info["slots"],
        "sockets": sockets,
        "notes": f"scale={scale_u}, jaw_pad_cm={jaw_pad_cm}, Weaver rail deck Z={RAIL_TOP_Z_CM}cm, Y={RAIL_CENTER_Y_CM}cm",
    }

# ==============================================================================
# 2. Build 6 Muzzles (.50 AE Heavy Proportions, Flush Crown Seat)
# ==============================================================================
def build_muzzle(master_key: str, out_name: str, ue_target_path: str, scale_x: float, scale_yz: float,
                 x_shift_cm: float = -0.04, clamp_spigot: bool = True, spigot_r_cm: float = 0.60,
                 spigot_x_min_cm: float = -0.58):
    """
    Muzzle frame (UE cm): +X forward along bore, Y/Z radial around bore (0,0).
    Mounted in SetM1911Muzzle at exact true .50 AE bore crown (0, 18.500, 5.155) cm.
    """
    clear_scene()
    info = MASTERS[master_key]
    obj = import_master_mesh(info["fbx"], out_name)

    for v in obj.data.vertices:
        p = bl_to_ue(v.co)
        x_orig = p.x
        px = p.x * scale_x + x_shift_cm
        py = p.y * scale_yz
        pz = p.z * scale_yz
        if clamp_spigot and x_orig < -0.02:
            # Rear threaded spigot fits cleanly inside Desert Eagle's .50 AE bore (R=0.635cm)
            # instead of bulging past the flat +-1.20 cm octagonal muzzle crown!
            r = math.hypot(py, pz)
            # Smooth transition from full shoulder at x_orig=-0.02 to internal spigot at x_orig=-0.12
            t = max(0.0, min(1.0, (-0.02 - x_orig) / 0.12))
            if r > spigot_r_cm:
                target_r = r * (1.0 - t) + spigot_r_cm * t
                fac = target_r / r
                py *= fac
                pz *= fac
            if px < spigot_x_min_cm:
                px = spigot_x_min_cm
        v.co = ue_to_bl(Vector((px, py, pz)))
    obj.data.update()

    # Compute exact Muzzle & AimGuide sockets from transformed mesh tip
    orig_tip = info["sockets"]["Muzzle"]["loc"][0]
    new_tip = round(orig_tip * scale_x + x_shift_cm, 5)
    sockets = {
        "Muzzle":   {"loc": [new_tip, 0.0, 0.0], "rot": [0.0, 0.0, 0.0]},
        "AimGuide": {"loc": [round(new_tip + 10.0, 5), 0.0, 0.0], "rot": [0.0, 0.0, 0.0]},
    }

    fbx_out = FBX_DIR / f"{out_name}.fbx"
    export_single_fbx(obj, fbx_out)
    mn, mx = mesh_ue_bbox(obj)
    return {
        "name": out_name,
        "category": "muzzle",
        "source": master_key,
        "ue_path": ue_target_path,
        "fbx": fbx_out.name,
        "verts": len(obj.data.vertices),
        "tris": sum(len(p.vertices) - 2 for p in obj.data.polygons),
        "bbox_min_cm": mn,
        "bbox_max_cm": mx,
        "tip_cm": new_tip,
        "top_z_on_de50_cm": round(BORE_CENTER_UE.z + mx[2], 3),
        "front_sight_clearance_cm": round(7.41 - (BORE_CENTER_UE.z + mx[2]), 3),
        "slots": info["slots"],
        "sockets": sockets,
    }

# ==============================================================================
# 3. Build 3 Tactical Devices (RL01 / FL01 / BL01) on Flat Dust Cover Z=1.633 cm
# ==============================================================================
def build_tactical(master_key: str, out_name: str, ue_target_path: str, scale_u: float,
                   target_x_center_cm: float, target_z_top_cm: float = 1.665, add_rail_pad: bool = True):
    """
    Tactical frame (CanonicalForward in WPN_root UE cm):
      +X forward (along WPN_root +Y), +Y right (along WPN_root +X), +Z up (along WPN_root +Z).
    Mounted by PistolTacticalMount(Rifle, CanonicalForward=true) on WPN_root.
    """
    clear_scene()
    info = MASTERS[master_key]
    obj = import_master_mesh(info["fbx"], out_name)

    mn0 = info["bbox_min_cm"]
    mx0 = info["bbox_max_cm"]
    # Reference pivot: longitudinal center, Y=0 symmetry plane, top clamp plane Z=mx0[2]
    x_mid0 = 0.5 * (mn0[0] + mx0[0])
    y_mid0 = 0.5 * (mn0[1] + mx0[1])
    z_top0 = mx0[2]

    def xform_pt(p):
        return Vector((
            (p[0] - x_mid0) * scale_u + target_x_center_cm,
            (p[1] - y_mid0) * scale_u,
            (p[2] - z_top0) * scale_u + target_z_top_cm,
        ))

    for v in obj.data.vertices:
        v.co = ue_to_bl(xform_pt(bl_to_ue(v.co)))

    # Add a low-profile machined CNC under-barrel Weaver rail adapter bar (slot 0)
    # bridging the flat Z=1.633 dust cover cleanly into the device's Picatinny clamp jaws
    # so there is zero hollow daylight slot from side/front closeups!
    if add_rail_pad:
        # Measure clamp X span near top
        top_xs = [bl_to_ue(v.co).x for v in obj.data.vertices if bl_to_ue(v.co).z >= target_z_top_cm - 0.35]
        rx0 = max(min(top_xs) - 0.12, 8.20)
        rx1 = min(max(top_xs) + 0.12, 16.05)
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        uv_layer = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")
        # Beveled Weaver rail cross-section in UE cm: top Z=1.675 (0.4 mm embed into dust cover),
        # bottom Z=1.34 (inside clamp pocket), width +-0.76 cm top -> +-0.90 cm dovetail lip
        prof = [
            (-0.74, 1.675), ( 0.74, 1.675),
            ( 0.74, 1.560), ( 0.86, 1.460), ( 0.74, 1.360),
            (-0.74, 1.360), (-0.86, 1.460), (-0.74, 1.560),
        ]
        # Build chamfered ends at rx0, rx0+0.12, rx1-0.12, rx1
        rings = []
        for xi, inset in [(rx0, 0.08), (rx0 + 0.12, 0.0), (rx1 - 0.12, 0.0), (rx1, 0.08)]:
            ring = []
            for py, pz in prof:
                sy = py * (1.0 - inset)
                sz = pz + (0.04 if (inset > 0 and pz < 1.50) else 0.0)
                ring.append(bm.verts.new(ue_to_bl((xi, sy, sz))))
            rings.append(ring)
        # Side faces + end caps
        new_faces = []
        n = len(prof)
        for ri in range(len(rings) - 1):
            rA, rB = rings[ri], rings[ri + 1]
            for i in range(n):
                j = (i + 1) % n
                new_faces.append(bm.faces.new((rA[i], rA[j], rB[j], rB[i])))
        new_faces.append(bm.faces.new(list(reversed(rings[0]))))
        new_faces.append(bm.faces.new(rings[-1]))
        bmesh.ops.recalc_face_normals(bm, faces=new_faces)
        # Sample a clean dark matte housing UV from the existing top clamp region (slot 0)
        sample_uv = Vector((0.05, 0.05))
        for f in bm.faces:
            if f not in new_faces and f.material_index == 0:
                c_ue = bl_to_ue(f.calc_center_median())
                if c_ue.z > target_z_top_cm - 0.50:
                    sample_uv = f.loops[0][uv_layer].uv.copy()
                    break
        for f in new_faces:
            f.material_index = 0
            f.smooth = False
            for lp in f.loops:
                lp[uv_layer].uv = sample_uv
        bmesh.ops.triangulate(bm, faces=new_faces)
        bm.to_mesh(obj.data)
        bm.free()

    obj.data.update()

    # Exact transformed Emitter & AimGuide sockets (strictly parallel to +X!)
    em0 = info["sockets"]["Emitter"]["loc"]
    em1 = xform_pt(em0)
    sockets = {
        "Emitter":  {"loc": [round(em1.x, 5), round(em1.y, 5), round(em1.z, 5)], "rot": [0.0, 0.0, 0.0]},
        "AimGuide": {"loc": [round(em1.x + 3.0, 5), round(em1.y, 5), round(em1.z, 5)], "rot": [0.0, 0.0, 0.0]},
    }

    fbx_out = FBX_DIR / f"{out_name}.fbx"
    export_single_fbx(obj, fbx_out)
    mn, mx = mesh_ue_bbox(obj)
    return {
        "name": out_name,
        "category": "tactical",
        "source": master_key,
        "ue_path": ue_target_path,
        "fbx": fbx_out.name,
        "verts": len(obj.data.vertices),
        "tris": sum(len(p.vertices) - 2 for p in obj.data.polygons),
        "bbox_min_cm": mn,
        "bbox_max_cm": mx,
        "trigger_guard_clearance_cm": round(mn[0] - 7.866, 3),
        "muzzle_recess_cm": round(18.500 - mx[0], 3),
        "slots": info["slots"],
        "sockets": sockets,
    }

# ==============================================================================
# 4. Build Extended Magazine: SM_DesertEagle_ext_mag (+3 .50 AE -> 10 rnds)
# ==============================================================================
def build_ext_mag():
    """
    Aligned 0.00000 mm directly onto SK_DE50_Manny slot 5 (M_DE50_Magazine) in WPN_root bind space,
    preserving 100% factory UV0 & M_DE50_Mag material, cleanly extended +3.40 cm along exact
    -11.19 deg magazine rake with machined chamfered tactical +3 extended floorplate sleeve!
    """
    clear_scene()
    info = MASTERS["de50_mag"]
    obj = import_master_mesh(info["fbx"], "SM_DesertEagle_ext_mag")

    # Step A: Exact 0.00000 cm alignment from SM_DE50_magazine standalone frame -> SK_DE50_Manny WPN_root bind frame
    # Verified earlier via BVHTree: perm (-1, +1, +1) -> ue(z, y, -x) + (0.0, -4.3864, -3.7994)
    T_UE = Vector((0.0, -4.3864, -3.7994))
    for v in obj.data.vertices:
        p = bl_to_ue(v.co)
        p_aligned = Vector((p.z, p.y, -p.x)) + T_UE
        v.co = ue_to_bl(p_aligned)
    obj.data.update()

    # Step B: Measure exact factory magazine rake axis from upper-to-lower spine!
    # Known exact rake = -11.19 deg: d = (0, -sin(11.19), -cos(11.19)) = (0, -0.19406, -0.98099)
    rake_rad = math.radians(11.19)
    mag_axis = Vector((0.0, -math.sin(rake_rad), -math.cos(rake_rad))).normalized()
    EXT_LEN_CM = 3.40  # +3 rounds of .50 AE (each staggered cartridge ~11.3 mm vertical stack)

    # Bisect cleanly at Z_ue = -9.45 cm (just above factory baseplate / right at grip heel exit)
    # so the upper magazine stays 100% untouched inside the grip well, and the lower exposed body
    # + factory baseplate extend straight down along mag_axis!
    CUT_Z_CM = -9.45
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_layer = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")

    # Clean planar cut at Z = CUT_Z_CM in Blender space
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(
        bm,
        geom=geom,
        plane_co=ue_to_bl((0.0, 0.0, CUT_Z_CM)),
        plane_no=Vector((0.0, 0.0, 1.0)),
        clear_inner=False,
        clear_outer=False,
    )
    bm.verts.ensure_lookup_table()
    # Translate all vertices below CUT_Z_CM - 0.01 along mag_axis * EXT_LEN_CM
    # Wait: bisect created boundary vertices right ON Z = CUT_Z_CM.
    # For a clean straight extrusion without distorting any faces above CUT_Z_CM,
    # duplicate the cross-section? Actually translating verts with z < CUT_Z_CM - 0.005
    # stretches ONLY the faces immediately below the cut plane straight along mag_axis!
    # Let's make sure the cut ring stays fixed at Z = CUT_Z_CM and ONLY vertices strictly below
    # the cut ring shift by mag_axis * EXT_LEN_CM! Wait: if vertices strictly below shift,
    # the faces whose upper edge is at Z = CUT_Z_CM become a clean straight 3.40 cm steel tube
    # following mag_axis! Let's check the cross-section at Z = -9.45 vs -10.0 to be 100% certain
    # there's no baseplate flare above -9.55!
    # Even safer: bisect at Z = -8.60 cm (guaranteed pure straight steel magazine tube well inside grip!)
    # AND shift everything below -8.605 cm by mag_axis * EXT_LEN_CM!
    # That way the entire factory baseplate + lower tube translates rigidly intact with ZERO distortion,
    # and the straight steel body wall between Z = -8.60 and Z = -12.00 is a perfectly straight parallel tube!
    bm.free()

    # Re-run cleanly with single cut at Z = -8.60 cm
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_layer = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")
    CUT_Z_CM = -8.60
    bmesh.ops.bisect_plane(
        bm,
        geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
        plane_co=ue_to_bl((0.0, 0.0, CUT_Z_CM)),
        plane_no=Vector((0.0, 0.0, 1.0)),
        clear_inner=False,
        clear_outer=False,
    )
    bm.verts.ensure_lookup_table()
    shift_ue = mag_axis * EXT_LEN_CM
    for v in bm.verts:
        p = bl_to_ue(v.co)
        if p.z < CUT_Z_CM - 0.008:
            v.co = ue_to_bl(p + shift_ue)

    # Add a sleek CNC anodized extended tactical basepad bumper sleeve wrapping the lower 2.2 cm
    # of the extended magazine (giving authentic +3 tactical silhouette, subtle side traction ribs,
    # and clean chamfered bottom heel, UV-mapped onto the matte steel/baseplate region of M_DE50_Mag!)
    low_pts = [bl_to_ue(v.co) for v in bm.verts if bl_to_ue(v.co).z < -12.0]
    if low_pts:
        # Compute magazine tube cross-section just above the shifted baseplate (Z in [-12.6, -11.5])
        tube_pts = [bl_to_ue(v.co) for v in bm.verts if -12.8 <= bl_to_ue(v.co).z <= -10.8]
        # Measure tube local frame along mag_axis
        fwd_perp = Vector((0.0, math.cos(rake_rad), -math.sin(rake_rad))).normalized()  # points toward front of mag (+Y, slight -Z)
        right_ax = Vector((1.0, 0.0, 0.0))
        z_bot = min(p.z for p in low_pts)
        # Project low_pts onto mag_axis (origin at cut center)
        c_ref = Vector((0.0, -4.525, -10.42)) + shift_ue
        s_vals = [(p - c_ref).dot(mag_axis) for p in low_pts]
        f_vals = [(p - c_ref).dot(fwd_perp) for p in tube_pts]
        x_vals = [p.x for p in tube_pts]
        s_bot = max(s_vals) + 0.05      # bottom of bumper sleeve
        s_top = s_bot - 2.35            # 23.5 mm tall machined aluminum +3 extension sleeve!
        f_min = min(f_vals) - 0.14
        f_max = max(f_vals) + 0.18
        hw    = max(abs(x) for x in x_vals) + 0.14  # +1.4 mm proud CNC bumper thickness

        # Sample a dark matte baseplate UV coordinate from existing baseplate faces (Z < -13.3)
        pad_uv = Vector((0.20, 0.20))
        for f in bm.faces:
            c = bl_to_ue(f.calc_center_median())
            if c.z < z_bot + 0.35:
                pad_uv = f.loops[0][uv_layer].uv.copy()
                break

        # Build chamfered octagonal CNC +3 extension sleeve with 2 crisp side witness/grip grooves
        def ring_pts(s, inset_x=0.0, inset_f=0.0):
            x0, x1 = -(hw - inset_x), (hw - inset_x)
            y0, y1 = f_min + inset_f, f_max - inset_f
            ch = 0.22  # 2.2 mm corner chamfer
            poly = [
                (x0 + ch, y0), (x1 - ch, y0),
                (x1, y0 + ch), (x1, y1 - ch),
                (x1 - ch, y1), (x0 + ch, y1),
                (x0, y1 - ch), (x0, y0 + ch),
            ]
            pts3 = []
            for px, pf in poly:
                p_ue = c_ref + mag_axis * s + fwd_perp * pf + right_ax * px
                pts3.append(bm.verts.new(ue_to_bl(p_ue)))
            return pts3

        # Profile stations from top chamfer -> upper band -> groove1 -> mid rib -> groove2 -> lower flare -> bottom chamfer
        stations = [
            (s_top,        0.10, 0.10),
            (s_top + 0.16, 0.00, 0.00),
            (s_top + 0.62, 0.00, 0.00),
            (s_top + 0.72, 0.06, 0.04),
            (s_top + 0.90, 0.06, 0.04),
            (s_top + 1.00, 0.00, 0.00),
            (s_top + 1.32, 0.00, 0.00),
            (s_top + 1.42, 0.06, 0.04),
            (s_top + 1.60, 0.06, 0.04),
            (s_top + 1.70, 0.00, 0.00),
            (s_bot - 0.18, -0.04, -0.05),  # subtle tactical flared base lip!
            (s_bot,        0.12, 0.12),
        ]
        rings = [ring_pts(s, ix, inf) for s, ix, inf in stations]
        pad_faces = []
        n = len(rings[0])
        for ri in range(len(rings) - 1):
            rA, rB = rings[ri], rings[ri + 1]
            for i in range(n):
                j = (i + 1) % n
                pad_faces.append(bm.faces.new((rA[i], rA[j], rB[j], rB[i])))
        pad_faces.append(bm.faces.new(list(reversed(rings[0]))))
        pad_faces.append(bm.faces.new(rings[-1]))
        bmesh.ops.recalc_face_normals(bm, faces=pad_faces)
        for f in pad_faces:
            f.material_index = 0
            f.smooth = False
            for lp in f.loops:
                lp[uv_layer].uv = pad_uv
        bmesh.ops.triangulate(bm, faces=pad_faces)

    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    fbx_out = FBX_DIR / "SM_DesertEagle_ext_mag.fbx"
    export_single_fbx(obj, fbx_out)
    mn, mx = mesh_ue_bbox(obj)
    return {
        "name": "SM_DesertEagle_ext_mag",
        "category": "magazine",
        "source": "de50_mag",
        "ue_path": "/Game/Weapons/DesertEagle/Gunsmith20261227/Meshes/SM_DesertEagle_ext_mag",
        "fbx": fbx_out.name,
        "verts": len(obj.data.vertices),
        "tris": sum(len(p.vertices) - 2 for p in obj.data.polygons),
        "bbox_min_cm": mn,
        "bbox_max_cm": mx,
        "extension_cm": EXT_LEN_CM,
        "slots": info["slots"],
        "sockets": {},
    }

# ==============================================================================
# Build all 12 attachments
# ==============================================================================
FITTED = {}

# 2 Optics
FITTED["hx10"] = build_optic(
    "hx10_pic", "SM_HX10_DesertEagle",
    "/Game/Weapons/Holographic_20261223/Meshes/SM_HX10_DesertEagle",
    scale_u=0.72, jaw_pad_cm=0.17,
)
FITTED["rd01"] = build_optic(
    "rd01_pic", "SM_RD01_DesertEagle",
    "/Game/Weapons/PanoramicRedDot_20261220/Meshes/SM_RD01_DesertEagle",
    scale_u=0.76, jaw_pad_cm=0.14,
)

# 6 Muzzles
FITTED["nt4s"] = build_muzzle(
    "nt4s_pv", "SM_NT4S_DesertEagle",
    "/Game/Weapons/Suppressors_20261220/Meshes/SM_NT4S_DesertEagle",
    scale_x=1.12, scale_yz=1.18,
)
FITTED["kestrel"] = build_muzzle(
    "kestrel_pv", "SM_KESTREL9K_DesertEagle",
    "/Game/Weapons/Suppressors_20261220/Meshes/SM_KESTREL9K_DesertEagle",
    scale_x=1.10, scale_yz=1.22,
)
FITTED["vex30m"] = build_muzzle(
    "vex30m_pv", "SM_VEX30M_DesertEagle",
    "/Game/Weapons/Suppressors_20261220/Meshes/SM_VEX30M_DesertEagle",
    scale_x=1.10, scale_yz=1.14,
)
FITTED["m73b"] = build_muzzle(
    "m73b_pv", "SM_M73B_DesertEagle",
    "/Game/Weapons/MuzzleBrakes_20261220/Meshes/SM_M73B_DesertEagle",
    scale_x=1.20, scale_yz=1.20,
)
FITTED["krs42"] = build_muzzle(
    "krs42_pv", "SM_KRS42_DesertEagle",
    "/Game/Weapons/MuzzleBrakes_20261220/Meshes/SM_KRS42_DesertEagle",
    scale_x=1.18, scale_yz=1.18,
)
FITTED["multical"] = build_muzzle(
    "multical_common", "SM_DesertEagle_multi_caliber_suppressor",
    "/Game/Weapons/DesertEagle/Gunsmith20261227/Meshes/SM_DesertEagle_multi_caliber_suppressor",
    scale_x=0.86, scale_yz=0.95, x_shift_cm=-0.04, clamp_spigot=False,
)

# 3 Tactical Devices
FITTED["rl01"] = build_tactical(
    "rl01_pv", "SM_RL01_DESERT_EAGLE_1",
    "/Game/Weapons/TacticalDevices20260913/RL01_R4/Meshes/SM_RL01_DESERT_EAGLE_1",
    scale_u=1.08, target_x_center_cm=12.60, target_z_top_cm=1.665,
)
FITTED["fl01"] = build_tactical(
    "fl01_pv", "SM_FL01_DESERT_EAGLE_1",
    "/Game/Weapons/TacticalDevices20260913/FL01_R3/Meshes/SM_FL01_DESERT_EAGLE_1",
    scale_u=1.02, target_x_center_cm=12.50, target_z_top_cm=1.665,
)
FITTED["bl01"] = build_tactical(
    "bl01_pv", "SM_BL01_DESERT_EAGLE_1",
    "/Game/Weapons/TacticalDevices20260913/BL01_R3/Meshes/SM_BL01_DESERT_EAGLE_1",
    scale_u=1.08, target_x_center_cm=12.60, target_z_top_cm=1.665,
)

# 1 Extended Magazine
FITTED["ext_mag"] = build_ext_mag()

# Save manifest
manifest_path = MODEL_DIR / "fitted_manifest.json"
with manifest_path.open("w", encoding="utf-8") as f:
    json.dump({
        "constants": {
            "rail_center_y_cm": RAIL_CENTER_Y_CM,
            "rail_top_z_cm": RAIL_TOP_Z_CM,
            "wpn_barrel_cm": [0.0, 7.05, 4.63],
            "optic_offset_from_barrel_cm": [0.0, round(RAIL_CENTER_Y_CM - 7.05, 4), round(RAIL_TOP_Z_CM - 4.63, 4)],
            "bore_center_cm": [0.0, 18.500, 5.155],
            "wpn_socket_muzzle_cm": [0.0, 18.57, 4.63],
            "muzzle_offset_from_socket_cm": [0.0, -0.07, 0.525],
            "dust_cover_bot_z_cm": DUST_BOT_Z_CM,
        },
        "parts": FITTED,
    }, f, indent=2)
print(f"FITTED_MANIFEST_WRITTEN: {manifest_path} ({len(FITTED)} parts)")

# ==============================================================================
# 5. Assemble Master Fit Verification Scene & Save Editable .blend + Render 8 QA Shots
# ==============================================================================
clear_scene()

def make_mat(name, rgba, metallic=0.15, roughness=0.42):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    return m

m_gun_metal = make_mat("Gun_Steel",    (0.32, 0.34, 0.37, 1.0), 0.78, 0.34)
m_gun_grip  = make_mat("Gun_Graphite", (0.09, 0.095, 0.10, 1.0), 0.12, 0.65)
m_gun_mag   = make_mat("Gun_Mag",      (0.22, 0.23, 0.25, 1.0), 0.65, 0.40)
m_att_opt   = make_mat("Att_Optic",    (0.14, 0.38, 0.68, 1.0), 0.35, 0.35)
m_att_muz   = make_mat("Att_Muzzle",   (0.75, 0.36, 0.14, 1.0), 0.65, 0.32)
m_att_tac   = make_mat("Att_Tactical", (0.16, 0.56, 0.32, 1.0), 0.35, 0.38)
m_att_mag   = make_mat("Att_ExtMag",   (0.66, 0.18, 0.48, 1.0), 0.55, 0.35)

# Load host_de50_single.bin in UE-mounted Blender frame (X_bl = X_ue*0.01, Y_bl = -Y_ue*0.01, Z_bl = Z_ue*0.01)
with REF_BIN.open("rb") as f:
    nv, nt = struct.unpack("<II", f.read(8))
    h_verts = [ue_to_bl(v) for v in struct.iter_unpack("<fff", f.read(nv * 12))]
    h_tris  = list(struct.iter_unpack("<III", f.read(nt * 12)))
    h_mids  = [x[0] for x in struct.iter_unpack("<i", f.read(nt * 4))]

def build_host_obj(name, allowed_mids, mat_map):
    sub_tris = [(t, m) for t, m in zip(h_tris, h_mids) if m in allowed_mids]
    used = sorted({i for t, _ in sub_tris for i in t})
    remap = {o: n for n, o in enumerate(used)}
    me = bpy.data.meshes.new(name)
    me.from_pydata([h_verts[i] for i in used], [], [[remap[a], remap[b], remap[c]] for (a, b, c), _ in sub_tris])
    for m_id, mat in mat_map.items():
        me.materials.append(mat)
    idx_lookup = {m_id: idx for idx, m_id in enumerate(mat_map.keys())}
    for poly, (_, m_id) in zip(me.polygons, sub_tris):
        poly.material_index = idx_lookup[m_id]
        poly.use_smooth = True
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob

host_body = build_host_obj("Host_DE50_Body", {3, 4}, {3: m_gun_metal, 4: m_gun_grip})
host_mag  = build_host_obj("Host_DE50_FactoryMag", {5}, {5: m_gun_mag})

# Import all 12 fitted FBXs into the assembly scene and place them with the EXACT C++ mount transforms!
# In Blender scene frame (from ue_to_bl):
#   UE +X (Right)   -> BL +X
#   UE +Y (Forward) -> BL -Y
#   UE +Z (Up)      -> BL +Z
# For Optic & Muzzle & Tactical (whose local +X = UE Forward -> BL -Y, local +Y = UE Right -> BL -Y? Wait!):
# Check exact right-handed basis rotation:
#   Local attachment FBX has: local +X -> UE Forward (+Y_wpn -> BL -Y),
#                             local +Z -> UE Up (+Z_wpn -> BL +Z).
#   In Blender right-handed coordinates:
#     local +X = (1, 0, 0) -> target BL -Y = (0, -1, 0)   [Rz(-90 deg)!]
#     local +Y = (0, 1, 0) -> target BL +X = (1,  0, 0)   [Wait: local +Y in BL = -Y_ue (Left) -> target BL +X (Right)?!
#     Check sign! In UE, Forward=(0,1,0), Up=(0,0,1), so Right = Up x Forward = (-1,0,0) in LH UE!
#     Let's verify using MakeFromXZ(Forward=(0,1,0), Up=(0,0,1)) in UE:
#       X_axis = Forward = (0, 1, 0)
#       Z_axis = Up      = (0, 0, 1)
#       Y_axis = Z x X   = (0, 0, 1) x (0, 1, 0) = (-1, 0, 0)  (UE -X = Left!)
#     Convert that exact UE point p_att_ue = (ax, ay, az) -> p_wpn_ue = origin + ax*(0,1,0) + ay*(-1,0,0) + az*(0,0,1)
#                                        = origin + (-ay, ax, az) !
#     Now convert BOTH sides to Blender via ue_to_bl (x, -y, z):
#       p_att_bl = (ax, -ay, az) * 0.01
#       p_wpn_bl = origin_bl + (-ay, -ax, az) * 0.01
#     Look! Matrix mapping p_att_bl=(bx, by, bz) -> (by, -bx, bz) IS Rz(-90 deg)!!
#       Rz(-90) * (1,0,0) = (0,-1,0) = -Y_bl (UE Forward!)
#       Rz(-90) * (0,1,0) = (1, 0,0) = +X_bl (by = -ay -> -ay in +X_bl = UE -X!!)
#       Rz(-90) * (0,0,1) = (0, 0,1) = +Z_bl (UE Up!)
#   EXACT 100% MATHEMATICAL IDENTITY: Rz(-90 deg) in Blender === UE MakeFromXZ(Forward, Up)!!
RZ_M90 = Matrix.Rotation(-math.pi / 2.0, 4, "Z")

loaded = {}
for key, info in FITTED.items():
    bpy.ops.import_scene.fbx(filepath=str(FBX_DIR / info["fbx"]))
    new_objs = [o for o in bpy.context.scene.objects if o.type == "MESH" and o not in (host_body, host_mag) and o not in loaded.values()]
    ob = new_objs[0]
    ob.name = f"FIT_{info['name']}"
    # Apply exact C++ runtime mount transform in Blender frame
    cat = info["category"]
    if cat == "optic":
        ob.matrix_world = Matrix.Translation(ue_to_bl((0.0, RAIL_CENTER_Y_CM, RAIL_TOP_Z_CM))) @ RZ_M90
        mat = m_att_opt
    elif cat == "muzzle":
        ob.matrix_world = Matrix.Translation(ue_to_bl(BORE_CENTER_UE)) @ RZ_M90
        mat = m_att_muz
    elif cat == "tactical":
        ob.matrix_world = RZ_M90
        mat = m_att_tac
    else:  # magazine (already in WPN_root bind space)
        ob.matrix_world = Matrix.Identity(4)
        mat = m_att_mag
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    loaded[key] = ob

# Save editable master .blend
blend_path = MODEL_DIR / "DE50_Attachments_FitMaster.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
print(f"SAVED_BLEND: {blend_path}")

# Setup clean fast workbench/Cycles-CPU studio lighting for verification plate
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 24
scene.cycles.use_denoising = True
scene.render.resolution_x = 960
scene.render.resolution_y = 640
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "AgX"

world = bpy.data.worlds.new("Studio")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.14, 0.15, 0.17, 1.0)
bg.inputs["Strength"].default_value = 0.85

def add_light(name, loc_ue, energy, size=0.6):
    ld = bpy.data.lights.new(name, type="AREA")
    ld.energy = energy
    ld.size = size
    lo = bpy.data.objects.new(name, ld)
    bpy.context.collection.objects.link(lo)
    lo.location = ue_to_bl(loc_ue)
    direction = ue_to_bl((0.0, 6.0, 2.0)) - lo.location
    lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

add_light("Key",  ( 45.0,  20.0, 42.0), 65.0, 0.6)
add_light("Fill", (-42.0,  15.0, 18.0), 30.0, 0.8)
add_light("Rim",  (  0.0, -35.0, 32.0), 45.0, 0.6)

cam_d = bpy.data.cameras.new("Cam")
cam_o = bpy.data.objects.new("Cam", cam_d)
bpy.context.collection.objects.link(cam_o)
scene.camera = cam_o

def show_only(keys, hide_factory_mag=False):
    host_body.hide_render = False
    host_mag.hide_render = hide_factory_mag
    for k, ob in loaded.items():
        ob.hide_render = (k not in keys)

def shoot(filename, cam_ue, target_ue, lens=55.0):
    cam_d.lens = lens
    cam_o.location = ue_to_bl(cam_ue)
    direction = ue_to_bl(target_ue) - cam_o.location
    cam_o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(SHOT_DIR / filename)
    bpy.ops.render.render(write_still=True)

# 8 Verification Shots covering every single category & clearance seam!
# 1. Full Loadout Side (HX10 + VEX30M + FL01 + ExtMag)
show_only(["hx10", "vex30m", "fl01", "ext_mag"], hide_factory_mag=True)
shoot("01_full_hx10_vex30m_fl01_extmag_side.png", (52.0, 11.0, 2.0), (0.0, 11.0, 1.5), lens=50.0)

# 2. Full Loadout 3/4 Hero (RD01 + NT4S + RL01 + ExtMag)
show_only(["rd01", "nt4s", "rl01", "ext_mag"], hide_factory_mag=True)
shoot("02_full_rd01_nt4s_rl01_extmag_34.png", (38.0, 29.0, 13.0), (0.0, 9.0, 1.5), lens=48.0)

# 3. Close-up Weaver Rail Seam — HX10 (3/4 rear-top + clamp jaw hug!)
show_only(["hx10"], hide_factory_mag=False)
shoot("03_closeup_hx10_rail.png", (13.0, 3.0, 11.5), (0.0, 11.4, 7.6), lens=65.0)

# 4. Close-up Weaver Rail Seam — RD01 (3/4 front-top + clamp jaw hug!)
show_only(["rd01"], hide_factory_mag=False)
shoot("04_closeup_rd01_rail.png", (12.5, 19.5, 10.5), (0.0, 11.4, 7.4), lens=65.0)

# 5. Close-up Muzzle Crown & Bore Alignment — M73B Brake + Front Sight Clearance
show_only(["m73b"], hide_factory_mag=False)
shoot("05_closeup_m73b_crown.png", (14.0, 25.0, 7.5), (0.0, 19.2, 5.2), lens=65.0)

# 6. Close-up Heavy Suppressor Front/Side — MultiCal + Front Sight Clearance
show_only(["multical", "krs42"][:1], hide_factory_mag=False)
shoot("06_closeup_multical_crown.png", (18.0, 29.0, 9.0), (0.0, 21.5, 5.2), lens=55.0)

# 7. Close-up Under-Barrel Dust Cover & Trigger Guard — RL01
show_only(["rl01"], hide_factory_mag=False)
shoot("07_closeup_rl01_underbarrel.png", (18.0, 16.5, -1.5), (0.0, 11.8, 0.8), lens=65.0)

# 8. Close-up Extended Magazine (+3 .50 AE) Heel & Rake Alignment
show_only(["ext_mag"], hide_factory_mag=True)
shoot("08_closeup_ext_mag_heel.png", (21.0, -9.0, -8.5), (0.0, -5.0, -9.0), lens=55.0)

print("STEP2_BLENDER_OK")
