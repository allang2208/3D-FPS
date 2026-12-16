"""Blender 5.1 Cycles OptiX Relief Baker for:
  1) WallV32 (4 pixel-locked Gothic Crypt Broken-Brick Wall variants: 384x384 + 48 periodic apron, 2.40m x 2.40m, 0.068m depth!)
  2) SentinelDoor Relief (512x512 sculpted Gothic double-door relief: 2.52m x 3.20m, 0.052m depth!)

Bakes crisp high-poly Tangent Normal + Cycles Cavity AO via OptiX GPU and archives .blend masters to F drive.
"""
from __future__ import annotations

from pathlib import Path
import bpy
import bmesh
import numpy as np

SRC_ROOT  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/HiddenPassage")
WALL_REL  = SRC_ROOT / "WallV32" / "02_Relief"
WALL_BAKE = SRC_ROOT / "WallV32" / "03_BakedPBR"
DOOR_REL  = SRC_ROOT / "DoorRelief" / "02_Relief"
DOOR_BAKE = SRC_ROOT / "DoorRelief" / "03_BakedPBR"

WALL_VARIANTS = [
    "v0_weathered",
    "v1_cracked_chipped",
    "v2_missing_bricks",
    "v3_damp_eroded",
]


def setup_optix_cycles():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.use_denoising = False
    scene.cycles.samples = 48
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 2
    scene.cycles.bake_type = "NORMAL"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type in ("OPTIX", "CUDA"))
    scene.render.bake.use_selected_to_active = True
    scene.render.bake.margin = 4
    scene.render.bake.use_clear = True


def load_height_bpy(h16_path: Path) -> np.ndarray:
    img = bpy.data.images.load(str(h16_path))
    img.colorspace_settings.name = "Non-Color"
    iw, ih = img.size[0], img.size[1]
    px = np.empty(iw * ih * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    # Blender image pixels are bottom-to-top (row 0 = V=0, row ih-1 = V=1)!
    h_arr = px[0::4].reshape((ih, iw))
    bpy.data.images.remove(img)
    return h_arr


def build_periodic_relief_mesh(name: str, h16_path: Path, grid_n: int, apron: int, tile_m: float, amp_m: float, periodic: bool) -> bpy.types.Object:
    h_img = load_height_bpy(h16_path)
    ih, iw = h_img.shape

    tot_n = grid_n + 2 * apron
    cell = tile_m / float(grid_n)
    origin = -tile_m * 0.5 - apron * cell

    bm = bmesh.new()
    verts = []
    for iy in range(tot_n + 1):
        row = []
        v_coord = (iy - apron) / float(grid_n)
        for ix in range(tot_n + 1):
            u_coord = (ix - apron) / float(grid_n)
            if periodic:
                uu = u_coord % 1.0
                vv = v_coord % 1.0
            else:
                uu = min(1.0, max(0.0, u_coord))
                vv = min(1.0, max(0.0, v_coord))
            px = min(iw - 1, int(uu * (iw - 1)))
            py = min(ih - 1, int(vv * (ih - 1)))  # bpy image row 0 is already V=0 (bottom)!
            z = float(h_img[py, px]) * amp_m
            x = origin + ix * cell
            y = origin + iy * cell
            row.append(bm.verts.new((x, y, z)))
        verts.append(row)

    for iy in range(tot_n):
        r0 = verts[iy]
        r1 = verts[iy + 1]
        for ix in range(tot_n):
            bm.faces.new((r0[ix], r0[ix + 1], r1[ix + 1], r1[ix]))

    bm.normal_update()
    if sum(f.normal.z for f in bm.faces) < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()
    me = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_low_bake_plane(name: str, tile_m: float, z_pos: float) -> bpy.types.Object:
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    hs = tile_m * 0.5
    v0 = bm.verts.new((-hs, -hs, z_pos))
    v1 = bm.verts.new((+hs, -hs, z_pos))
    v2 = bm.verts.new((+hs, +hs, z_pos))
    v3 = bm.verts.new((-hs, +hs, z_pos))
    f = bm.faces.new((v0, v1, v2, v3))
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop, uv in zip(f.loops, uvs):
        loop[uv_lay].uv = uv
    me = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def bake_pair(high_obj, low_obj, res: int, cage_extrusion: float, max_ray_dist: float, out_n: Path, out_ao: Path):
    scene = bpy.context.scene
    mat = bpy.data.materials.new("BakeMat_" + low_obj.name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out_node = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])
    img_node = nt.nodes.new("ShaderNodeTexImage")
    low_obj.data.materials.clear()
    low_obj.data.materials.append(mat)

    # Select high -> active low
    bpy.ops.object.select_all(action="DESELECT")
    high_obj.hide_viewport = False
    high_obj.hide_render = False
    low_obj.hide_viewport = False
    low_obj.hide_render = False
    high_obj.select_set(True)
    low_obj.select_set(True)
    bpy.context.view_layer.objects.active = low_obj

    scene.render.bake.cage_extrusion = cage_extrusion
    scene.render.bake.max_ray_distance = max_ray_dist

    # 1) Tangent Normal Bake (OpenGL +Y -> converted to UE5 DirectX -Y in pack step)
    img_n = bpy.data.images.new("BakeN_" + low_obj.name, width=res, height=res, alpha=False)
    img_n.colorspace_settings.name = "Non-Color"
    img_node.image = img_n
    nt.nodes.active = img_node
    scene.cycles.samples = 16
    scene.cycles.bake_type = "NORMAL"
    scene.render.bake.normal_space = "TANGENT"
    bpy.ops.object.bake(type="NORMAL")
    out_n.parent.mkdir(parents=True, exist_ok=True)
    img_n.filepath_raw = str(out_n)
    img_n.file_format = "PNG"
    img_n.save()

    # 2) Cycles Cavity AO Bake (short world AO distance captures deep brick joints & missing-brick pockets!)
    img_ao = bpy.data.images.new("BakeAO_" + low_obj.name, width=res, height=res, alpha=False)
    img_ao.colorspace_settings.name = "Non-Color"
    img_node.image = img_ao
    nt.nodes.active = img_node
    scene.cycles.samples = 48
    scene.cycles.bake_type = "AO"
    if not scene.world:
        scene.world = bpy.data.worlds.new("AO_World")
    scene.world.light_settings.distance = 0.24
    bpy.ops.object.bake(type="AO")
    out_ao.parent.mkdir(parents=True, exist_ok=True)
    img_ao.filepath_raw = str(out_ao)
    img_ao.file_format = "PNG"
    img_ao.save()

    high_obj.hide_viewport = True
    high_obj.hide_render = True
    low_obj.hide_viewport = True
    low_obj.hide_render = True
    print(f"[OPTIX-BAKE] Saved {out_n.name} & {out_ao.name} ({res}x{res})")


def main():
    WALL_BAKE.mkdir(parents=True, exist_ok=True)
    DOOR_BAKE.mkdir(parents=True, exist_ok=True)

    # 1) Bake all 4 WallV32 variants (384x384 + 48 periodic apron, 2.40m tile, 0.068m depth!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    setup_optix_cycles()
    for v in WALL_VARIANTS:
        hi = build_periodic_relief_mesh(f"WallHi_{v}", WALL_REL / f"height16_{v}.png", grid_n=384, apron=48, tile_m=2.40, amp_m=0.068, periodic=True)
        lo = build_low_bake_plane(f"WallLo_{v}", tile_m=2.40, z_pos=0.072)
        bake_pair(hi, lo, res=1024, cage_extrusion=0.06, max_ray_dist=0.16, out_n=WALL_BAKE / f"raw_N_{v}.png", out_ao=WALL_BAKE / f"raw_AO_{v}.png")
    bpy.ops.wm.save_as_mainfile(filepath=str(WALL_REL / "HM_HP_CryptWall_Relief_Master.blend"))

    # 2) Bake Sentinel Door Sculpted Relief (512x512, 2.52m width, 0.052m depth -> 2048x2048 Normal & AO!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    setup_optix_cycles()
    hi_d = build_periodic_relief_mesh("DoorHi_Relief", DOOR_REL / "door_height16.png", grid_n=512, apron=12, tile_m=2.52, amp_m=0.052, periodic=False)
    lo_d = build_low_bake_plane("DoorLo_Relief", tile_m=2.52, z_pos=0.058)
    bake_pair(hi_d, lo_d, res=2048, cage_extrusion=0.05, max_ray_dist=0.14, out_n=DOOR_BAKE / "raw_N_door.png", out_ao=DOOR_BAKE / "raw_AO_door.png")
    bpy.ops.wm.save_as_mainfile(filepath=str(DOOR_REL / "HM_HP_SentinelDoor_Relief_Master.blend"))
    print("[BAKE-ALL-DONE] WallV32 (4 variants) + SentinelDoor 2K Cycles OptiX bakes complete!")


if __name__ == "__main__":
    main()
