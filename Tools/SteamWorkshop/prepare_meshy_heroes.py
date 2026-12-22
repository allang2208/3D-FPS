"""Normalize the 3 Meshy Hero GLBs into canonical UE 5.8 / Workshop Master PBR assets.

Outputs for each hero:
  - Unpacked & UE5-standardized 4K/2K textures: T_SW_<Name>_{BC,ORM,N}.png (ORM: R=AO/1, G=Roughness, B=Metallic; N: DirectX -Y)
  - Clean grounded, front-facing (-Y), real-world-meter-scaled .blend: SourceAssets/.../PBR/SM_SW_<Name>.blend
  - UE 5.8 Nanite-ready .fbx: SourceAssets/.../Export/SM_SW_<Name>.fbx
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import bpy
import numpy as np

MESHY_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/SteamWorkshop/MeshyOutputs")
SRC_BASE  = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/SteamWorkshop")
BLEND_DIR = SRC_BASE / "PBR"
EXP_DIR   = SRC_BASE / "Export"
TEX_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/SteamWorkshop/Textures")

for d in (BLEND_DIR, EXP_DIR, TEX_DIR):
    d.mkdir(parents=True, exist_ok=True)


def find_linked_image(nt: bpy.types.NodeTree, bsdf: bpy.types.Node, socket_name: str):
    """Walk backward from a Principled BSDF socket to find its Image Texture node."""
    visited = set()
    stack = [bsdf.inputs[socket_name]]
    while stack:
        inp = stack.pop()
        if not inp.is_linked:
            continue
        for lk in inp.links:
            nd = lk.from_node
            if nd in visited:
                continue
            visited.add(nd)
            if nd.type == "TEX_IMAGE" and nd.image is not None:
                return nd.image
            for sub in nd.inputs:
                if sub.is_linked:
                    stack.append(sub)
    return None


def save_image_numpy(arr_rgba: np.ndarray, path: Path, is_data: bool) -> None:
    h, w, _ = arr_rgba.shape
    im = bpy.data.images.new(path.stem, width=w, height=h, alpha=False, float_buffer=False)
    im.colorspace_settings.name = "Non-Color" if is_data else "sRGB"
    im.pixels.foreach_set(np.clip(arr_rgba, 0.0, 1.0).astype(np.float32).ravel())
    im.filepath_raw = str(path)
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def wire_ue_pbr_mat(obj: bpy.types.Object, mat_name: str, bc_p: Path, orm_p: Path, n_p: Path) -> None:
    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def ld(p: Path, cs: str):
        im = bpy.data.images.load(str(p), check_existing=False)
        im.colorspace_settings.name = cs
        return im

    t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = ld(bc_p, "sRGB")
    t_orm = nt.nodes.new("ShaderNodeTexImage"); t_orm.image = ld(orm_p, "Non-Color")
    sep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    ao_m = nt.nodes.new("ShaderNodeMix"); ao_m.data_type = "RGBA"; ao_m.blend_type = "MULTIPLY"; ao_m.inputs["Factor"].default_value = 0.20
    nt.links.new(t_bc.outputs["Color"], ao_m.inputs["A"]); nt.links.new(sep.outputs["Red"], ao_m.inputs["B"])
    nt.links.new(ao_m.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    t_n = nt.nodes.new("ShaderNodeTexImage"); t_n.image = ld(n_p, "Non-Color")
    sep_n = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(t_n.outputs["Color"], sep_n.inputs["Color"])
    inv_g = nt.nodes.new("ShaderNodeMath"); inv_g.operation = "SUBTRACT"; inv_g.inputs[0].default_value = 1.0
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    comb_n = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
    nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 1.0
    nt.links.new(comb_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    obj.data.materials.clear()
    obj.data.materials.append(mat)


def main() -> None:
    t0 = time.time()
    specs = [
        # tag, sm_name, tex_prefix, mat_name, glb, target_dim_m, dim_axis, yaw_deg
        # yaw_deg aligns operator/front face strictly to -Y!
        ("01_steam_boiler", "SM_SW_SteamBoiler",     "T_SW_SteamBoiler",     "M_SW_SteamBoiler",     MESHY_DIR / "01_steam_boiler.glb", 3.20, "X", 0.0),
        ("02_steam_press",  "SM_SW_SteamDropHammer", "T_SW_SteamDropHammer", "M_SW_SteamDropHammer", MESHY_DIR / "02_steam_press.glb",  3.15, "Z", 0.0),
        ("03_metal_lathe",  "SM_SW_BeltMetalLathe",  "T_SW_BeltMetalLathe",  "M_SW_BeltMetalLathe",  MESHY_DIR / "03_metal_lathe.glb",  2.50, "X", 180.0),
    ]
    receipt = {}
    for tag, sm_name, tex_prefix, mat_name, glb, target_dim, axis, yaw_deg in specs:
        ts = time.time()
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(glb))
        meshes = [o for o in bpy.data.objects if o.type == "MESH"]
        bpy.ops.object.select_all(action="DESELECT")
        for o in meshes: o.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        if len(meshes) > 1:
            bpy.ops.object.join()
        obj = bpy.context.view_layer.objects.active
        obj.name = sm_name; obj.data.name = sm_name
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

        # Rotate around Z so front faces -Y, then center XY, ground Z=0, and scale to exact industrial dimensions
        if abs(yaw_deg) > 1e-3:
            obj.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)

        me = obj.data
        n = len(me.vertices)
        co = np.empty(n * 3, dtype=np.float32); me.vertices.foreach_get("co", co); co = co.reshape(n, 3)
        co[:, 0] -= 0.5 * (co[:, 0].min() + co[:, 0].max())
        co[:, 1] -= 0.5 * (co[:, 1].min() + co[:, 1].max())
        co[:, 2] -= co[:, 2].min()
        spans = co.max(axis=0) - co.min(axis=0)
        ref = spans[0] if axis == "X" else (spans[1] if axis == "Y" else spans[2])
        co *= (target_dim / max(float(ref), 1e-4))
        me.vertices.foreach_set("co", co.ravel())
        me.update()
        me.calc_loop_triangles()
        sz_cm = [round(float(x) * 100.0, 1) for x in (co.max(axis=0) - co.min(axis=0))]

        # Extract embedded Meshy 4K textures -> UE5 standard (_BC sRGB, _ORM linear, _N DirectX -Y)
        mat_in = me.materials[0]
        nt = mat_in.node_tree
        bsdf = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
        im_bc = find_linked_image(nt, bsdf, "Base Color")
        im_mr = find_linked_image(nt, bsdf, "Roughness") or find_linked_image(nt, bsdf, "Metallic")
        im_n  = find_linked_image(nt, bsdf, "Normal")

        bc_path  = TEX_DIR / f"{tex_prefix}_BC.png"
        orm_path = TEX_DIR / f"{tex_prefix}_ORM.png"
        n_path   = TEX_DIR / f"{tex_prefix}_N.png"

        # Save BC directly (preserves full 4K sRGB fidelity!)
        im_bc.filepath_raw = str(bc_path)
        im_bc.file_format = "PNG"
        im_bc.save()

        # Convert glTF MetallicRoughness (G=Rough, B=Metal, R=unused/1) -> UE5 ORM (R=AO/1, G=Rough, B=Metal)
        w, h = im_mr.size
        mr = np.empty(w * h * 4, dtype=np.float32); im_mr.pixels.foreach_get(mr); mr = mr.reshape(h, w, 4)
        # Check if R channel already has AO or is uniform 1/0; if mean < 0.05 set to 1.0
        if mr[:, :, 0].mean() < 0.05:
            mr[:, :, 0] = 1.0
        mr[:, :, 3] = 1.0
        save_image_numpy(mr, orm_path, is_data=True)

        # Convert glTF OpenGL Normal (+Y) -> UE5 DirectX Normal (-Y) by inverting Green channel
        wn, hn = im_n.size
        nx = np.empty(wn * hn * 4, dtype=np.float32); im_n.pixels.foreach_get(nx); nx = nx.reshape(hn, wn, 4)
        nx[:, :, 1] = 1.0 - nx[:, :, 1]
        nx[:, :, 3] = 1.0
        save_image_numpy(nx, n_path, is_data=True)

        # Remove old packed materials/images and wire clean canonical UE5 PBR material
        for m in list(bpy.data.materials): bpy.data.materials.remove(m)
        for im in list(bpy.data.images): bpy.data.images.remove(im)
        wire_ue_pbr_mat(obj, mat_name, bc_path, orm_path, n_path)

        fbx_path = EXP_DIR / f"{sm_name}.fbx"
        bpy.ops.object.select_all(action="DESELECT"); obj.select_set(True); bpy.context.view_layer.objects.active = obj
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
            axis_forward="-Y", axis_up="Z", apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",
            mesh_smooth_type="FACE", use_tspace=True, bake_anim=False, path_mode="STRIP",
        )
        blend_path = BLEND_DIR / f"{sm_name}.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

        receipt[tag] = {
            "sm_name": sm_name, "tris": len(me.loop_triangles), "verts": len(me.vertices),
            "size_cm": sz_cm, "yaw_applied_deg": yaw_deg,
            "textures": {"bc": str(bc_path), "orm": str(orm_path), "n": str(n_path), "res": [w, h]},
            "fbx": str(fbx_path), "blend": str(blend_path),
            "elapsed_s": round(time.time() - ts, 1),
        }
        print(f"MESHY_HERO_READY {sm_name} tris={len(me.loop_triangles)} size_cm={sz_cm} elapsed={receipt[tag]['elapsed_s']}s", flush=True)

    (SRC_BASE / "meshy-heroes-receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"ALL_MESHY_HEROES_DONE total_s={round(time.time() - t0, 1)}", flush=True)


if __name__ == "__main__":
    main()
