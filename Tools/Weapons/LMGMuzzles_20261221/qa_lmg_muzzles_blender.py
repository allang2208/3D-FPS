"""Quick Blender EEVEE junction QA sheet showing all 5 upgraded muzzles mounted on actual PKM & M249 barrels."""
from pathlib import Path
import math, bpy
from mathutils import Vector, Quaternion, Matrix, Euler

OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMGMuzzles_20261221")
FITTED_BLEND = OUT_ROOT / "LMGMuzzles_Fitted.blend"
PKM_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PKMUpgrade_20261221\Model_R2\PKM_GameMaster_R2.blend")
M249_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M249Upgrade_20261221\M249_Master_R1.blend")
WORK_DIR = Path(r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\Audit\MuzzleQA")
WORK_DIR.mkdir(parents=True, exist_ok=True)

ITEMS = ["M73B", "KRS42", "NT4S", "KESTREL9K", "VEX30M"]


def setup_studio(scene, target_pos, cam_offset):
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = 640
    scene.render.resolution_y = 360
    scene.render.image_settings.file_format = 'PNG'
    if not scene.world:
        scene.world = bpy.data.worlds.new("QAWorld")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.14, 0.16, 0.19, 1.0)
        bg.inputs[1].default_value = 1.2

    for o in list(bpy.data.objects):
        if o.type in ('CAMERA', 'LIGHT'):
            bpy.data.objects.remove(o, do_unlink=True)

    cam_d = bpy.data.cameras.new("QACam")
    cam_d.lens = 65.0
    cam = bpy.data.objects.new("QACam", cam_d)
    scene.collection.objects.link(cam)
    cam.location = Vector(target_pos) + Vector(cam_offset)
    direction = Vector(target_pos) - cam.location
    cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam

    for name, off, energy, size in [
        ("Key",  (0.35, -0.25, 0.35), 40.0, 0.35),
        ("Fill", (-0.30, 0.20, 0.15), 22.0, 0.45),
        ("Rim",  (0.05,  0.35, 0.25), 30.0, 0.30),
    ]:
        ld = bpy.data.lights.new(name, 'AREA')
        ld.energy = energy
        ld.size = size
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(target_pos) + Vector(off)
        lo.rotation_euler = (Vector(target_pos) - lo.location).to_track_quat('-Z', 'Y').to_euler()


def render_pkm():
    bpy.ops.wm.open_mainfile(filepath=str(PKM_BLEND))
    scene = bpy.context.scene
    # Hide factory flash hider
    fh = bpy.data.objects.get("PKM_SlottedFlashHider")
    if fh:
        fh.hide_render = True
        fh.hide_viewport = True

    # PKM blend coords are in cm (scale 1.0 = 1 cm in Blender world, where MuzzleMount is (0, 78.7037, 7.7853))!
    # Our fitted SM_*_PKM_LOD0 is in meters (0.01*cm) with UE -Y forward -> Blender +Y forward!
    # Check rotation: UE mount uses Yaw=PI around Z on a mesh whose forward is -Y -> in UE, forward becomes +Y!
    # Wait: in Blender, our SM_*_PKM_LOD0 has p_bl = (x_ue, -y_ue, z_ue)*0.001, so tip (y_ue < 0) is at +y_bl!
    # And PKM barrel in PKM_GameMaster_R2.blend points along +Y! So NO yaw rotation needed in Blender, just scale=100 (m -> cm) + translate!
    imgs = []
    for k in ITEMS:
        oname = f"SM_{k}_PKM_LOD0"
        with bpy.data.libraries.load(str(FITTED_BLEND), link=False) as (a, b):
            b.objects = [oname]
        ob = bpy.data.objects[oname]
        scene.collection.objects.link(ob)
        ob.location = Vector((-0.00381814, 78.70370393, 7.78526890))
        ob.rotation_euler = Euler((0.0, 0.0, 0.0), 'XYZ')
        ob.scale = Vector((100.0, 100.0, 100.0))

        # Camera aims at barrel-muzzle junction (Y=81 cm for brakes, Y=86 cm for suppressors)
        cy = 81.5 if k in ("M73B", "KRS42") else 86.0
        dist = 24.0 if k in ("M73B", "KRS42") else 34.0
        setup_studio(scene, (0.0, cy, 7.8), (dist, -dist * 0.25, dist * 0.18))
        # Scale lights for cm scene
        for o in bpy.data.objects:
            if o.type == 'LIGHT':
                o.location = Vector((0.0, cy, 7.8)) + (o.location - Vector((0.0, cy, 7.8))) * 100.0
                o.data.energy *= 10000.0
                o.data.size *= 100.0
        outp = WORK_DIR / f"pkm_{k}.png"
        scene.render.filepath = str(outp)
        bpy.ops.render.render(write_still=True)
        imgs.append((f"PKM | {k}", outp))
        bpy.data.objects.remove(ob, do_unlink=True)
    return imgs


def render_m249():
    bpy.ops.wm.open_mainfile(filepath=str(M249_BLEND))
    scene = bpy.context.scene
    # Hide factory muzzle and arms and bipod
    obj = bpy.data.objects["PKM08_ExportAssembly"]
    mats = [m.name if m else "" for m in obj.data.materials]
    # Delete polygons belonging to M249_Factory_Muzzle and Skin_* so they don't render
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    import bmesh
    bm = bmesh.from_edit_mesh(obj.data)
    hide_idx = {i for i, mn in enumerate(mats) if mn in ("M249_Factory_Muzzle", "M249_Bipod") or mn.startswith("Skin_")}
    del_faces = [f for f in bm.faces if f.material_index in hide_idx]
    bmesh.ops.delete(bm, geom=del_faces, context='FACES')
    bmesh.update_edit_mesh(obj.data)
    bpy.ops.object.mode_set(mode='OBJECT')

    # Exact UE WPN_root -> Blender world transform!
    # In UE: v_comp_cm = t_ue + q_ue @ v_wpn_cm
    # Convert v_bl_m (where SM_*_M249 is in Blender meters: v_ue_cm = (x*100, -y*100, z*100)) to M249 Blender meters:
    q_ue = Quaternion((1e-6, -0.043619, -1e-6, 0.999048)).normalized()
    t_ue = Vector((5.7687, -14.3748, -9.8353))
    # Build 4x4 matrix mapping SM_M249 local Blender meters -> M249 world Blender meters
    # M_ue2bl = diag(0.01, -0.01, 0.01), M_bl2ue = diag(100, -100, 100)
    M_bl2ue = Matrix.Diagonal((100.0, -100.0, 100.0, 1.0))
    M_ue2bl = Matrix.Diagonal((0.01, -0.01, 0.01, 1.0))
    M_wpn = Matrix.Translation(t_ue) @ q_ue.to_matrix().to_4x4()
    M_fit = M_ue2bl @ M_wpn @ M_bl2ue

    # Junction world point in Blender m (for Y_wpn = 51 cm / 56 cm)
    def wpn_to_bl(x_cm, y_cm, z_cm):
        v_ue = t_ue + q_ue @ Vector((x_cm, y_cm, z_cm))
        return Vector((v_ue.x * 0.01, -v_ue.y * 0.01, v_ue.z * 0.01))

    imgs = []
    for k in ITEMS:
        oname = f"SM_{k}_M249_LOD0"
        with bpy.data.libraries.load(str(FITTED_BLEND), link=False) as (a, b):
            b.objects = [oname]
        ob = bpy.data.objects[oname]
        scene.collection.objects.link(ob)
        ob.matrix_world = M_fit

        cy = 52.0 if k in ("M73B", "KRS42") else 56.5
        dist = 0.24 if k in ("M73B", "KRS42") else 0.34
        target = wpn_to_bl(-0.7951, cy, 8.2256)
        setup_studio(scene, target, (dist, dist * 0.22, dist * 0.16))
        outp = WORK_DIR / f"m249_{k}.png"
        scene.render.filepath = str(outp)
        bpy.ops.render.render(write_still=True)
        imgs.append((f"M249 | {k}", outp))
        bpy.data.objects.remove(ob, do_unlink=True)
    return imgs


def main():
    render_pkm()
    render_m249()
    print("BLENDER_JUNCTION_RENDERS_OK", WORK_DIR, flush=True)


if __name__ == '__main__':
    main()
