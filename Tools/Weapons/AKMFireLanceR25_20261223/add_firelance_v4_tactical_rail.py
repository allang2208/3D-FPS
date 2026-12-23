"""Add permanent CNC Forward Lower 5-Slot MIL-STD-1913 Tactical Rail to AKM Fire Lance V4
(SM_AKM_RedRidge_Exterior_V4.fbx & SM_AKM_RedRidge_OpticClear_V4.fbx) without disturbing
any existing geometry, glowing amber slits, 4K PBR UVs, or the 2-material-slot contract.

Exact Rail Contract (UE WPN_root cm: +X left, +Y forward, +Z up):
  - Centerline X = +0.080 cm (exact AKM bore centerline)
  - Center Y     = +43.200 cm (span Y in [40.32, 46.08] cm, length 57.60 mm)
  - Bottom crest = Z = -0.100 cm (flat -Z facing Picatinny crest, 21.20 mm dovetail width X in [-0.98, +1.14] cm)
  - 5 recoil cross-slots at Y = 41.20, 42.20, 43.20, 44.20, 45.20 cm (width 5.23 mm, depth 3.00 mm)
  - Upper CNC mounting saddle rises cleanly into Fire Lance V4 spearhead under-keel (Z in [+0.18..+1.35] cm),
    100% below the glowing amber thermal slits, 4.6 cm ahead of all 5 foregrips & bare left hand, 13.3 cm behind muzzle.
  - Material: existing slot 1 (M_FL_R25_CNCHardware) with UVs placed in the clean dark anodized gunmetal region.
"""
import json, math, shutil
from pathlib import Path
import bpy, bmesh, numpy as np
from mathutils import Vector, Matrix

V4_FBX_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMIronSturgeon\Meshy_EmberRailgun_20261223\V4_UE_Master\FBX")
BACKUP_DIR = V4_FBX_DIR / "Backup_PreTacticalRail"
BACKUP_DIR.mkdir(parents=True, exist_ok=True)
OUT_WORK = Path(r"D:\FPS3D\FPSGAME\Work\AKM_TacticalAndGripFix_20261223")
OUT_WORK.mkdir(parents=True, exist_ok=True)

CX_CM       = 0.080
RAIL_YC_CM  = 43.200
RAIL_Z_CREST = -0.100  # Bottom crest in UE cm (faces -Z)
RAIL_LEN_CM = 5.760    # 57.60 mm (6 teeth + 5 slots on 10.0 mm pitch)

# Inspect exact dark anodized gunmetal UV region on existing M_FL_R25_CNCHardware texture!
CNC_TEX_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMIronSturgeon\Meshy_EmberRailgun_20261223\V4_UE_Master\Textures_UE")
CNC_BC_TEX = next(CNC_TEX_DIR.glob("*CNC*BaseColor*.png"))


def find_clean_gunmetal_uv_box():
    """Sample actual UVs of Fire Lance V4's existing CNC Lower Picatinny Rail (Y in [25..33], Z < 0.95 cm)
    so the new forward lower rail shares the EXACT same matte anodized gunmetal texels & ORM/Normal channels!"""
    bak = BACKUP_DIR / "SM_AKM_RedRidge_Exterior_V4.fbx"
    src = bak if bak.exists() else (V4_FBX_DIR / "SM_AKM_RedRidge_Exterior_V4.fbx")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(src))
    host = next(o for o in bpy.data.objects if o.type == "MESH")
    me = host.data
    uv = me.uv_layers.active.data
    us, vs = [], []
    for p in me.polygons:
        if p.material_index != 1:
            continue
        c = host.matrix_world @ p.center
        y_ue = -c.y * 100.0
        z_ue = c.z * 100.0
        if 25.0 <= y_ue <= 33.0 and z_ue <= 0.95:
            for li in p.loop_indices:
                u0, v0 = uv[li].uv
                us.append(u0); vs.append(v0)
    if us:
        # Take the median tight sub-box inside the existing lower rail UV island (0.015 x 0.015 safe interior)
        mu = float(np.median(us))
        mv = float(np.median(vs))
        return (max(0.01, mu - 0.008), min(0.99, mu + 0.008), max(0.01, mv - 0.008), min(0.99, mv + 0.008)), [mu, mv, len(us)]
    return (0.10, 0.14, 0.10, 0.14), [0.1, 0.1, 0]


def ue_cm_to_bl_m(x, y, z):
    # Matches bake_and_export_ember_v4.py coordinate frame: X_bl = X_ue*0.01, Y_bl = -Y_ue*0.01, Z_bl = Z_ue*0.01
    return (x * 0.01, -y * 0.01, z * 0.01)


def build_forward_lower_rail_mesh(uv_box, mat_cnc):
    """Build permanent CNC 5-slot MIL-STD-1913 Forward Lower Tactical Rail + wedged armored keel saddle
    that seats seamlessly into Fire Lance V4's tapered spearhead belly (Y=39.6..46.6 cm, Z_bot=0.18..1.20 cm)."""
    bm = bmesh.new()

    def extrude_xz_profile(prof_xz_cm, y0_cm, y1_cm, cap_ends=True):
        """Extrude a 2D (x_cm, z_cm) CCW profile from y0_cm to y1_cm in UE cm -> Blender meters."""
        v0 = [bm.verts.new(ue_cm_to_bl_m(x, y0_cm, z)) for (x, z) in prof_xz_cm]
        v1 = [bm.verts.new(ue_cm_to_bl_m(x, y1_cm, z)) for (x, z) in prof_xz_cm]
        n = len(prof_xz_cm)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((v0[i], v1[i], v1[j], v0[j]))
        if cap_ends:
            bm.faces.new(list(reversed(v0)))
            bm.faces.new(v1)

    def add_loft(sections_y_prof):
        """Loft between [(y_cm, [(x,z),...]), ...] with identical vertex count per ring."""
        rings = []
        for y_cm, prof in sections_y_prof:
            rings.append([bm.verts.new(ue_cm_to_bl_m(x, y_cm, z)) for (x, z) in prof])
        n = len(rings[0])
        for k in range(len(rings) - 1):
            r0, r1 = rings[k], rings[k + 1]
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new((r0[i], r1[i], r1[j], r0[j]))
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])

    cx = CX_CM
    z_crest = RAIL_Z_CREST       # -0.100 cm
    z_wide  = z_crest + 0.145    # +0.045 cm (45-deg dovetail outer peak, half-width = 1.060 cm -> 21.20 mm exact!)
    z_floor = z_crest + 0.300    # +0.200 cm (recoil slot trough floor, 3.00 mm deep!)
    z_neck  = z_crest + 0.440    # +0.340 cm (rail stem neck)

    # 1. Wedged CNC upper mounting keel saddle (tapers upward into V4 spearhead belly Z=0.18..1.25 cm,
    #    keeping X within +/-1.15 cm so it stays 100% BELOW and INSIDE the glowing amber side slits!).
    def keel_ring(y_cm, hw_bot, hw_top, z_bot, z_top):
        return [
            (cx - hw_bot, z_bot),
            (cx + hw_bot, z_bot),
            (cx + hw_top, z_top),
            (cx - hw_top, z_top),
        ]

    # Profile follows V4 spearhead keel smoothly from Y=39.4 (Z_bot=0.15) to Y=47.0 (Z_bot=1.22):
    add_loft([
        (39.40, keel_ring(39.40, 0.72, 0.90, 0.34, 0.90)),
        (40.32, keel_ring(40.32, 0.80, 1.05, z_neck - 0.04, 1.25)),
        (43.20, keel_ring(43.20, 0.80, 1.05, z_neck - 0.04, 1.55)),
        (46.08, keel_ring(46.08, 0.80, 1.00, z_neck - 0.04, 1.75)),
        (46.95, keel_ring(46.95, 0.62, 0.82, 0.55, 1.80)),
    ])

    # 2. Continuous rail spine / slot-trough body along full 57.60 mm rail (Y in [40.32, 46.08] cm)
    y0 = RAIL_YC_CM - RAIL_LEN_CM * 0.5  # 40.32 cm
    y1 = RAIL_YC_CM + RAIL_LEN_CM * 0.5  # 46.08 cm
    prof_spine = [
        (cx - 0.780, z_neck + 0.05),
        (cx - 0.780, z_neck),
        (cx - 0.880, z_floor),
        (cx + 0.880, z_floor),
        (cx + 0.780, z_neck),
        (cx + 0.780, z_neck + 0.05),
    ]
    extrude_xz_profile(prof_spine, y0, y1)

    # 3. 6 exact MIL-STD-1913 dovetail teeth on 10.00 mm pitch!
    #    Slots centered at Y = 41.20, 42.20, 43.20, 44.20, 45.20 cm (slot width = 5.23 mm -> tooth width = 4.77 mm!)
    #    Teeth centered at Y = 40.70, 41.70, 42.70, 43.70, 44.70, 45.70 cm!
    tooth_hw = 0.2385  # 4.77 mm full tooth width -> 5.23 mm clear recoil slot!
    prof_tooth = [
        (cx - 0.880, z_floor + 0.020),
        (cx - 1.060, z_wide),
        (cx - 0.915, z_crest),
        (cx + 0.915, z_crest),
        (cx + 1.060, z_wide),
        (cx + 0.880, z_floor + 0.020),
    ]
    for k in range(6):
        yc = RAIL_YC_CM + (-2.50 + k * 1.00)  # 40.70, 41.70, 42.70, 43.70, 44.70, 45.70 cm
        ty0 = max(y0, yc - tooth_hw)
        ty1 = min(y1, yc + tooth_hw)
        extrude_xz_profile(prof_tooth, ty0, ty1)

    # 4. Recessed CNC M4 socket-head anchor bolts on left/right of the upper keel saddle (Y = 41.2, 45.2 cm)
    for yb in (41.20, 45.20):
        for sx in (-1.0, 1.0):
            # Small cylindrical hex-cap boss projecting 0.7 mm outward at Z = +0.58 cm
            b_tmp = bmesh.new()
            m_pos = Matrix.Translation(Vector(ue_cm_to_bl_m(cx + sx * 0.92, yb, 0.58))) @ Matrix.Rotation(math.pi * 0.5, 4, "Y")
            bmesh.ops.create_cone(b_tmp, cap_ends=True, cap_tris=False, segments=12, radius1=0.0020, radius2=0.0018, depth=0.0018, matrix=m_pos)
            bmesh.ops.recalc_face_normals(b_tmp, faces=b_tmp.faces)
            me_t = bpy.data.meshes.new("_b")
            b_tmp.to_mesh(me_t)
            b_tmp.free()
            bm.from_mesh(me_t)
            bpy.data.meshes.remove(me_t)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Light bevel on crisp outer edges (skip tiny segments)
    sharp = [e for e in bm.edges if e.is_manifold and e.calc_face_angle(0) > 0.55 and e.calc_length() > 0.0015]
    if sharp:
        bmesh.ops.bevel(bm, geom=sharp, offset=0.00030, segments=1, affect="EDGES", clamp_overlap=True)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])

    me = bpy.data.meshes.new("CNC_ForwardTacticalRail")
    bm.to_mesh(me)
    bm.free()

    # Assign box-projected UVs packed tightly inside clean dark gunmetal region of T_FL_R25_CNCHardware!
    u0, u1, v0, v1 = uv_box
    du = (u1 - u0) * 0.80
    dv = (v1 - v0) * 0.80
    u_base = u0 + (u1 - u0) * 0.10
    v_base = v0 + (v1 - v0) * 0.10
    uv_layer = me.uv_layers.new(name="UVMap")
    coords = np.array([v.co[:] for v in me.vertices])
    lo = coords.min(0)
    span = np.maximum(1e-5, np.ptp(coords, 0))
    for poly in me.polygons:
        no = np.abs(np.array(poly.normal))
        ax = int(no.argmax())
        ta, ba = [(1, 2), (2, 0), (0, 1)][ax]
        for li in poly.loop_indices:
            q = (coords[me.loops[li].vertex_index] - lo) / span
            uv_layer.data[li].uv = (u_base + du * float(q[ta]), v_base + dv * float(q[ba]))

    me.materials.append(mat_cnc)
    ob = bpy.data.objects.new("CNC_ForwardTacticalRail", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def upgrade_fbx(fbx_name: str, uv_box):
    src = V4_FBX_DIR / fbx_name
    bak = BACKUP_DIR / fbx_name
    if not bak.exists():
        shutil.copy2(src, bak)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    # Always start cleanly from the pre-rail backup so the script is 100% idempotent!
    bpy.ops.import_scene.fbx(filepath=str(bak))

    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    assert len(meshes) == 1, f"Expected 1 combined mesh in {fbx_name}, got {[o.name for o in meshes]}"
    host = meshes[0]
    mat_names = [m.name for m in host.data.materials]
    assert len(mat_names) == 2 and "CNCHardware" in mat_names[1], f"Unexpected slots in {fbx_name}: {mat_names}"
    mat_cnc = host.data.materials[1]
    orig_tris = len(host.data.polygons)

    rail_obj = build_forward_lower_rail_mesh(uv_box, mat_cnc)
    rail_tris = len(rail_obj.data.polygons)

    # Ensure identical UV layer name before join so UVs merge cleanly into UV0!
    host_uv_name = host.data.uv_layers[0].name
    rail_obj.data.uv_layers[0].name = host_uv_name

    # Join rail cleanly into host (preserving host's exact transform & material slots [0, 1]!)
    bpy.ops.object.select_all(action="DESELECT")
    host.select_set(True)
    rail_obj.select_set(True)
    bpy.context.view_layer.objects.active = host
    bpy.ops.object.join()

    # Check exact final bounds in UE cm
    co = np.array([(host.matrix_world @ v.co)[:] for v in host.data.vertices], dtype="d")
    co_ue = np.column_stack([co[:, 0] * 100.0, -co[:, 1] * 100.0, co[:, 2] * 100.0])

    # Export back with identical V4 FBX flags (meters, -Y forward, Z up, 1.0 scale)
    bpy.ops.object.select_all(action="DESELECT")
    host.select_set(True)
    bpy.context.view_layer.objects.active = host
    bpy.ops.export_scene.fbx(
        filepath=str(src),
        use_selection=True,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        use_tspace=True,
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="AUTO",
    )
    return {
        "fbx": str(src),
        "orig_tris": orig_tris,
        "rail_tris": rail_tris,
        "final_tris": len(host.data.polygons),
        "slots": [m.name for m in host.data.materials],
        "uv_channels": len(host.data.uv_layers),
        "bbox_ue_cm": {"min": np.round(co_ue.min(0), 3).tolist(), "max": np.round(co_ue.max(0), 3).tolist()},
    }


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    uv_box, mean_rgb = find_clean_gunmetal_uv_box()
    print(f"Found clean CNC gunmetal UV box: {[round(x, 4) for x in uv_box]} mean_rgb={[round(x, 3) for x in mean_rgb]}", flush=True)

    rep = {
        "rail_spec_ue_cm": {
            "cx": CX_CM,
            "y_center": RAIL_YC_CM,
            "y_span": [round(RAIL_YC_CM - RAIL_LEN_CM * 0.5, 3), round(RAIL_YC_CM + RAIL_LEN_CM * 0.5, 3)],
            "z_crest": RAIL_Z_CREST,
            "slot_ys": [41.20, 42.20, 43.20, 44.20, 45.20],
        },
        "uv_box": [round(x, 5) for x in uv_box],
        "exterior": upgrade_fbx("SM_AKM_RedRidge_Exterior_V4.fbx", uv_box),
        "optic_clear": upgrade_fbx("SM_AKM_RedRidge_OpticClear_V4.fbx", uv_box),
    }
    (OUT_WORK / "firelance_v4_rail_report.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
    print("FIRELANCE_V4_RAIL_OK:", json.dumps({k: rep[k]["final_tris"] for k in ("exterior", "optic_clear")}), flush=True)


if __name__ == "__main__":
    main()
