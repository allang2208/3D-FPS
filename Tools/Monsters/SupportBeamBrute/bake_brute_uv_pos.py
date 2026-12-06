"""Stage 2A: Probe 218 cm SupportBeamBrute anatomical landmarks & bake 2048x2048 UV Position map."""
from __future__ import annotations

import json
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

GLB_PATH = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute\MeshyBody\Meshy_AI_The_Brute_in_Rags_20261205_texture_remesh_quad.glb")
WORK_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute\BlenderMaster\TextureBake")
WORK_DIR.mkdir(parents=True, exist_ok=True)
TARGET_HEIGHT_CM = 218.0


def main() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01  # 1 BU = 1 cm

    bpy.ops.import_scene.gltf(filepath=str(GLB_PATH))
    meshes = [o for o in scene.objects if o.type == "MESH"]
    obj = max(meshes, key=lambda o: len(o.data.vertices))
    mw = obj.matrix_world.copy()
    obj.parent = None
    obj.matrix_world = Matrix.Identity(4)
    obj.data.transform(mw)

    pts = np.array([v.co[:] for v in obj.data.vertices], dtype=np.float64)
    z_min, z_max = float(pts[:, 2].min()), float(pts[:, 2].max())
    raw_h = z_max - z_min
    scale = TARGET_HEIGHT_CM / raw_h
    cx = 0.5 * (float(pts[:, 0].min()) + float(pts[:, 0].max()))
    cy = float(np.median(pts[:, 1]))
    # Normalize to 218 cm tall, centered in X, feet resting at Z = 0.0
    m_norm = Matrix.Translation(Vector((-cx * scale, -cy * scale, -z_min * scale))) @ Matrix.Scale(scale, 4)
    obj.data.transform(m_norm)
    obj.data.update()

    pts = np.array([v.co[:] for v in obj.data.vertices], dtype=np.float64)
    print(f"SCALED_BBOX: min={pts.min(axis=0).round(2)} max={pts.max(axis=0).round(2)} verts={len(pts)} polys={len(obj.data.polygons)}", flush=True)

    # Probe cross-section widths along Z (every 10 cm from 0 to 218)
    slices = {}
    for zc in range(10, 215, 10):
        band = pts[np.abs(pts[:, 2] - zc) < 3.0]
        if len(band) > 10:
            # Also check split legs / arms
            center = band[np.abs(band[:, 0]) < 15.0]
            slices[str(zc)] = {
                "x_min": round(float(band[:, 0].min()), 1),
                "x_max": round(float(band[:, 0].max()), 1),
                "y_min": round(float(band[:, 1].min()), 1),
                "y_max": round(float(band[:, 1].max()), 1),
                "center_verts": int(len(center)),
            }
    # Fine probe crotch (Z=80..115) and armpit (Z=135..175) and neck (Z=175..195)
    fine = {}
    for zc in range(84, 114, 2):
        mid = pts[(np.abs(pts[:, 2] - zc) < 1.2) & (np.abs(pts[:, 0]) < 4.0)]
        fine[f"crotch_{zc}"] = int(len(mid))
    for zc in range(136, 178, 3):
        b = pts[np.abs(pts[:, 2] - zc) < 1.5]
        # Gap between torso and arm around |x|=22..38
        gap = b[(np.abs(b[:, 0]) > 24.0) & (np.abs(b[:, 0]) < 36.0)]
        fine[f"armgap_{zc}"] = int(len(gap))
    for zc in range(174, 216, 2):
        b = pts[(np.abs(pts[:, 2] - zc) < 1.5) & (np.abs(pts[:, 0]) < 22.0)]
        if len(b) > 5:
            fine[f"head_{zc}"] = [round(float(b[:, 0].min()), 1), round(float(b[:, 0].max()), 1), round(float(b[:, 1].min()), 1), round(float(b[:, 1].max()), 1)]

    landmarks = {
        "scale": scale,
        "bbox_min": pts.min(axis=0).tolist(),
        "bbox_max": pts.max(axis=0).tolist(),
        "slices": slices,
        "fine": fine,
    }
    (WORK_DIR / "brute_landmarks.json").write_text(json.dumps(landmarks, indent=2), encoding="utf-8")

    # Bake 2048x2048 World Position (R=X_norm, G=Y_norm, B=Z_norm) + Alpha UV Mask via Cycles EMIT!
    # Normalization: X in [-100, +100] -> [0, 1]; Y in [-60, +60] -> [0, 1]; Z in [0, 240] -> [0, 1]
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 1
    scene.cycles.use_denoising = False
    scene.render.bake.use_clear = True
    scene.render.bake.margin = 0  # zero margin so alpha / nonzero identifies exact UV islands!

    img_pos = bpy.data.images.new("BrutePosBake", width=2048, height=2048, alpha=True, float_buffer=True)
    img_pos.colorspace_settings.name = "Non-Color"

    mat = bpy.data.materials.new("BakePosMat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    comb = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(geom.outputs["Position"], sep.inputs["Vector"])

    def map_ch(in_sock, lo: float, hi: float):
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.clamp = True
        mr.inputs["From Min"].default_value = lo
        mr.inputs["From Max"].default_value = hi
        mr.inputs["To Min"].default_value = 0.0
        mr.inputs["To Max"].default_value = 1.0
        nt.links.new(in_sock, mr.inputs["Value"])
        return mr.outputs["Result"]

    nt.links.new(map_ch(sep.outputs["X"], -100.0, 100.0), comb.inputs["Red"])
    nt.links.new(map_ch(sep.outputs["Y"], -60.0, 60.0), comb.inputs["Green"])
    nt.links.new(map_ch(sep.outputs["Z"], 0.0, 240.0), comb.inputs["Blue"])
    nt.links.new(comb.outputs["Color"], emit.inputs["Color"])
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])

    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.image = img_pos
    nt.nodes.active = tex_node

    obj.data.materials.clear()
    obj.data.materials.append(mat)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    bpy.ops.object.bake(type="EMIT")

    # Save directly as numpy .npz (zero color management distortion, exact cm coords!)
    px = np.array(img_pos.pixels[:], dtype=np.float32).reshape(2048, 2048, 4)
    # Flip vertically to match PIL image coordinates (top-left origin!)
    px = px[::-1, :, :]
    pos_x = px[..., 0] * 200.0 - 100.0
    pos_y = px[..., 1] * 120.0 - 60.0
    pos_z = px[..., 2] * 240.0
    valid = px[..., 3] > 0.5
    np.savez_compressed(
        WORK_DIR / "brute_uv_pos.npz",
        x=pos_x.astype(np.float16),
        y=pos_y.astype(np.float16),
        z=pos_z.astype(np.float16),
        valid=valid,
    )
    print(f"BAKED_UV_POS_OK: valid_px={int(valid.sum())}/{2048*2048} ({valid.mean()*100:.1f}%), z_range=({pos_z[valid].min():.1f}, {pos_z[valid].max():.1f})", flush=True)


if __name__ == "__main__":
    main()
