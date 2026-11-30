"""Blender 5.1 Cycles studio close-up QA contact sheet for WitchHut-R5 assets."""
from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
from mathutils import Vector

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHutR5")
MANIFEST = SRC_ROOT / "arch_manifest_r5.json"
OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/WitchHutOutpostR5/BlenderQA")


def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = True
    sc.render.resolution_x = 960
    sc.render.resolution_y = 640
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("QAWorld")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.14, 0.16, 0.18, 1.0)
        bg.inputs[1].default_value = 0.7

    # Key sun + soft warm fill
    sun_d = bpy.data.lights.new("Sun", "SUN")
    sun_d.energy = 3.2
    sun_d.angle = math.radians(12.0)
    sun_o = bpy.data.objects.new("Sun", sun_d)
    sc.collection.objects.link(sun_o)
    sun_o.rotation_euler = (math.radians(48), math.radians(18), math.radians(-38))

    fill_d = bpy.data.lights.new("Fill", "SUN")
    fill_d.energy = 1.0
    fill_d.color = (0.85, 0.90, 1.0)
    fill_o = bpy.data.objects.new("Fill", fill_d)
    sc.collection.objects.link(fill_o)
    fill_o.rotation_euler = (math.radians(55), 0.0, math.radians(145))

    # Ground plane at Z=0
    bpy.ops.mesh.primitive_plane_add(size=60.0, location=(0.0, 0.0, 0.0))
    gnd = bpy.context.active_object
    gm = bpy.data.materials.new("GroundMat")
    gm.use_nodes = True
    bsdf = gm.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.15, 0.13, 0.10, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.92
    gnd.data.materials.append(gm)

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 38.0
    cam_o = bpy.data.objects.new("Cam", cam_d)
    sc.collection.objects.link(cam_o)
    sc.camera = cam_o
    return sc, cam_o


def import_fbx(path: str, loc=(0, 0, 0), yaw_deg=0.0):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    objs = [o for o in bpy.data.objects if o not in before]
    for o in objs:
        o.location = Vector(loc)
        o.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
    return objs


def aim_cam(cam, pos, target):
    cam.location = Vector(pos)
    d = Vector(target) - Vector(pos)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    mf = json.loads(MANIFEST.read_text(encoding="utf-8"))

    shots = []

    def render_shot(fname, title, setup_fn, cam_pos, cam_tgt):
        sc, cam = setup_scene()
        setup_fn()
        aim_cam(cam, cam_pos, cam_tgt)
        out_p = OUT_DIR / fname
        sc.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        shots.append((title, out_p))
        print(f"[BLENDER-QA] Rendered {fname}", flush=True)

    # 1. Expanded Cottage Front 3/4 (Exterior + Porch + OldChapel Plinth + 6 Windows)
    render_shot(
        "01_cottage_front_34.png",
        "01. Expanded 8.2x6.6m Cottage Front 3/4 (OldChapel Plinth & Porch)",
        lambda: import_fbx(mf["SM_WitchHut_Cottage_R5"]["lods"][0]["file"]),
        (7.8, 10.6, 4.2), (0.0, 1.5, 2.4),
    )
    # 2. Expanded Cottage Rear-West 3/4 (Chimney + Stepped Plinth + Quoins)
    render_shot(
        "02_cottage_rear_chimney.png",
        "02. Cottage Rear-West 3/4 (Chimney, Quoins, 2-Tier Plinth)",
        lambda: import_fbx(mf["SM_WitchHut_Cottage_R5"]["lods"][0]["file"]),
        (-8.6, -8.8, 4.4), (-1.2, -1.5, 2.8),
    )
    # 3. Outdoor Cauldron Rig Close-up (Irregular Soot Stones + Ash Bed + Trivet + Interlocking Trammel!)
    render_shot(
        "03_cauldron_rig_closeup.png",
        "03. Cauldron Hearth & Interlocking Trammel Tripod (Zero Air Gap)",
        lambda: import_fbx(mf["SM_WitchHut_CauldronRig_R5"]["lods"][0]["file"]),
        (2.4, 2.6, 1.45), (0.0, 0.0, 0.85),
    )
    # 4. Grounded Ashlar Runestone Dais + Forged Gothic Cage Close-up
    def setup_cage():
        import_fbx(mf["SM_WitchHut_CageBase_R5"]["lods"][0]["file"])
        import_fbx(mf["SM_WitchHut_CageBarrier_R5"]["lods"][0]["file"])

    render_shot(
        "04_dais_and_cage_closeup.png",
        "04. Grounded 24cm Ashlar Dais + Course-Hewn Runestones + Gothic Cage",
        setup_cage,
        (4.6, 3.8, 2.2), (0.0, 0.0, 1.35),
    )
    # 5. Normandy Compound Fences + GatePost + Totem Lineup
    def setup_fences():
        import_fbx(mf["SM_WitchHut_FencePanel_R5"]["lods"][0]["file"], loc=(-2.6, 0.0, 0.0))
        import_fbx(mf["SM_WitchHut_FenceBroken_R5"]["lods"][0]["file"], loc=(0.0, 0.0, 0.0))
        import_fbx(mf["SM_WitchHut_FencePost_R5"]["lods"][0]["file"], loc=(1.4, 0.0, 0.0))
        import_fbx(mf["SM_WitchHut_GatePost_R5"]["lods"][0]["file"], loc=(2.6, 0.0, 0.0))
        import_fbx(mf["SM_WitchHut_Totem_R5"]["lods"][0]["file"], loc=(4.1, 0.0, 0.0))

    render_shot(
        "05_fences_gate_totem.png",
        "05. Timber-Stone Fences + GatePost + Braided-Rope Totem",
        setup_fences,
        (1.0, 6.2, 1.9), (0.8, 0.0, 1.0),
    )
    # 6. Carved Normandy Apothecary Dispensary Cabinet
    render_shot(
        "06_apothecary_shelf.png",
        "06. Carved Apothecary Dispensary Cabinet (Cupboard + 4 Shelves)",
        lambda: import_fbx(mf["SM_WitchHut_Shelf_R5"]["lods"][0]["file"]),
        (1.5, 2.6, 1.35), (0.0, 0.0, 1.05),
    )

    meta = [{"title": t, "file": str(p)} for t, p in shots]
    (OUT_DIR / "shots.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"BLENDER_QA_RENDERS_OK -> {len(shots)} shots", flush=True)


if __name__ == "__main__":
    main()
