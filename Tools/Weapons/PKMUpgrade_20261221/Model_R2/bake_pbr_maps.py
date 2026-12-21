"""Fast RTX 3080 Ti OPTIX GPU PBR Baker (3x 4K + 1x 2K) from PKM_GameMaster_R2.blend:
Joins temporary atlas copies into ONE single mesh per atlas (21x fewer margin passes!) and caps AO/Bevel sub-samples
so all 4 atlases bake crisp, noise-free UE 5.8 SM6 BaseColor (sRGB), NormalDX (-Y), and packed ORM in ~60-90s total!"""
import os
import time
import json
import numpy as np
import bpy

MODEL_DIR = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PKMUpgrade_20261221\Model_R2"
MASTER_BLEND = os.path.join(MODEL_DIR, "PKM_GameMaster_R2.blend")
STATS_JSON = os.path.join(MODEL_DIR, "atlas_uv_stats.json")
OUT_TEX_DIR = os.path.join(MODEL_DIR, "Textures")
os.makedirs(OUT_TEX_DIR, exist_ok=True)


def setup_cycles_optix():
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 1
    sc.cycles.diffuse_bounces = 0
    sc.cycles.glossy_bounces = 0
    sc.cycles.transmission_bounces = 0
    sc.cycles.volume_bounces = 0
    sc.cycles.transparent_max_bounces = 2
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for dev_type in ('OPTIX', 'CUDA'):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type == dev_type]
                if gpus:
                    for d in prefs.devices:
                        d.use = (d.type == dev_type)
                    sc.cycles.device = 'GPU'
                    print(f"BAKE_GPU_ENABLED: {dev_type} ({len(gpus)} device(s))", flush=True)
                    break
            except Exception:
                pass
    except Exception as e:
        print(f"GPU fallback CPU: {e}", flush=True)

    sc.view_settings.view_transform = 'Raw'
    sc.view_settings.look = 'None'
    sc.view_settings.exposure = 0.0
    sc.render.bake.use_pass_direct = False
    sc.render.bake.use_pass_indirect = False
    sc.render.bake.use_pass_color = True
    sc.render.bake.use_selected_to_active = False
    sc.render.bake.use_clear = True
    sc.render.bake.margin_type = 'EXTEND'

    # Cap internal ShaderNodeAmbientOcclusion & ShaderNodeBevel sub-samples so GPU bake flies while staying razor sharp!
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        for n in m.node_tree.nodes:
            if n.type == 'AMBIENT_OCCLUSION':
                n.samples = 4
            elif n.type == 'BEVEL':
                n.samples = 3


def create_bake_image(name, res):
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    img = bpy.data.images.new(name=name, width=res, height=res, alpha=False, float_buffer=True)
    img.colorspace_settings.name = 'Non-Color'
    return img


def attach_bake_target_node(mats, img):
    nodes_created = []
    for m in mats:
        nt = m.node_tree
        for n in nt.nodes:
            n.select = False
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.name = "__BAKE_TARGET__"
        tn.image = img
        tn.select = True
        nt.nodes.active = tn
        nodes_created.append((nt, tn))
    return nodes_created


def cleanup_bake_target_nodes(nodes_created):
    for nt, tn in nodes_created:
        try:
            nt.nodes.remove(tn)
        except Exception:
            pass


def read_image_f32(img):
    w, h = img.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    return buf.reshape(h, w, 4).copy()


def save_png_native(arr_rgb_f32, filepath, is_srgb=False):
    h, w, _ = arr_rgb_f32.shape
    a = np.clip(arr_rgb_f32, 0.0, 1.0)
    if is_srgb:
        a = np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(np.maximum(a, 1e-8), 1.0 / 2.4) - 0.055)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(a, 0.0, 1.0)
    im = bpy.data.images.new(name="__SAVE_TMP__", width=w, height=h, alpha=False, float_buffer=False)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(rgba.ravel())
    im.filepath_raw = filepath
    im.file_format = 'PNG'
    im.save()
    bpy.data.images.remove(im)


def make_single_joined_bake_copy(objs, name):
    """Duplicate & join all objects in an atlas into ONE temporary object so Cycles executes 1 single GPU bake pass instead of 21!"""
    bpy.ops.object.select_all(action='DESELECT')
    copies = []
    for o in objs:
        dup = o.copy()
        dup.data = o.data.copy()
        bpy.context.scene.collection.objects.link(dup)
        dup.hide_viewport = False
        dup.hide_render = False
        # Ensure active UV is UVMap (preserve GripCheckUV if present!)
        uv = dup.data.uv_layers.get("UVMap")
        assert uv is not None, f"Missing UVMap on {o.name}"
        uv.active = True
        uv.active_render = True
        dup.select_set(True)
        copies.append(dup)
    bpy.context.view_layer.objects.active = copies[0]
    if len(copies) > 1:
        bpy.ops.object.join()
    joined = bpy.context.active_object
    joined.name = name
    uv = joined.data.uv_layers.get("UVMap")
    uv.active = True
    uv.active_render = True
    return joined


def bake_channel_via_emit(bake_obj, mats, res, input_name, samples=4, margin=10, ao_mode=False):
    t_p = time.time()
    sc = bpy.context.scene
    sc.cycles.samples = samples
    sc.render.bake.margin = margin

    img = create_bake_image(f"TMP_{input_name}", res)
    saved_links = []
    temp_nodes = []

    for m in mats:
        nt = m.node_tree
        out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
        bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        surf_in = out.inputs["Surface"]
        prev_sock = surf_in.links[0].from_socket if surf_in.is_linked else None
        saved_links.append((nt, surf_in, prev_sock))
        for lk in list(surf_in.links):
            nt.links.remove(lk)

        em = nt.nodes.new("ShaderNodeEmission")
        temp_nodes.append((nt, em))
        if ao_mode:
            ao_n = nt.nodes.new("ShaderNodeAmbientOcclusion")
            ao_n.samples = 6
            ao_n.inputs["Distance"].default_value = 2.2
            temp_nodes.append((nt, ao_n))
            nt.links.new(ao_n.outputs["AO"], em.inputs["Color"])
        else:
            pin = bsdf.inputs[input_name]
            if pin.is_linked:
                nt.links.new(pin.links[0].from_socket, em.inputs["Color"])
            else:
                val = pin.default_value
                if isinstance(val, float):
                    em.inputs["Color"].default_value = (val, val, val, 1.0)
                else:
                    em.inputs["Color"].default_value = tuple(val)
        nt.links.new(em.outputs["Emission"], surf_in)

    target_nodes = attach_bake_target_node(mats, img)
    bpy.ops.object.select_all(action='DESELECT')
    bake_obj.select_set(True)
    bpy.context.view_layer.objects.active = bake_obj
    bpy.ops.object.bake(type='EMIT')

    data = read_image_f32(img)

    cleanup_bake_target_nodes(target_nodes)
    for nt, tn in temp_nodes:
        try:
            nt.nodes.remove(tn)
        except Exception:
            pass
    for nt, surf_in, prev_sock in saved_links:
        for lk in list(surf_in.links):
            nt.links.remove(lk)
        if prev_sock:
            nt.links.new(prev_sock, surf_in)
    bpy.data.images.remove(img)
    print(f"   pass {input_name:10s} ({res}) done in {time.time() - t_p:.1f}s", flush=True)
    return data


def bake_normal_dx(bake_obj, mats, res, samples=4, margin=10):
    t_p = time.time()
    sc = bpy.context.scene
    sc.cycles.samples = samples
    sc.render.bake.margin = margin
    sc.render.bake.normal_space = 'TANGENT'
    sc.render.bake.normal_r = 'POS_X'
    sc.render.bake.normal_g = 'NEG_Y'  # DirectX / UE 5.8 native normal green channel!
    sc.render.bake.normal_b = 'POS_Z'

    img = create_bake_image("TMP_NORMALDX", res)
    target_nodes = attach_bake_target_node(mats, img)
    bpy.ops.object.select_all(action='DESELECT')
    bake_obj.select_set(True)
    bpy.context.view_layer.objects.active = bake_obj
    bpy.ops.object.bake(type='NORMAL')

    data = read_image_f32(img)
    cleanup_bake_target_nodes(target_nodes)
    bpy.data.images.remove(img)
    print(f"   pass NormalDX   ({res}) done in {time.time() - t_p:.1f}s", flush=True)
    return data


def bake_atlas(atlas_key, short_name, res, obj_names):
    t0 = time.time()
    objs = [bpy.data.objects[nm] for nm in obj_names if bpy.data.objects.get(nm)]
    assert objs, f"No objects for {atlas_key}"

    # Hide ALL original atlas members & opposing group so joined copy bakes with zero double-geometry z-fighting!
    is_bipod = ("Bipod" in atlas_key)
    obj_set = set(objs)
    for o in bpy.data.objects:
        if o.type != 'MESH':
            continue
        o_is_bipod = o.name.startswith("G_Bipod_")
        if o in obj_set or (o_is_bipod != is_bipod):
            o.hide_render = True
        else:
            # Keep other weapon assemblies visible during AO/Bevel so contact cavities (e.g. wood-to-receiver) cast real AO!
            o.hide_render = False

    bake_obj = make_single_joined_bake_copy(objs, f"__BAKE_{short_name}__")
    mats = [m for m in bake_obj.data.materials if m]
    margin = 10 if res >= 4096 else 8
    tag = "4K" if res >= 4096 else "2K"
    print(f"=== BAKING {atlas_key} ({res}x{res}, 1 joined mesh from {len(objs)} objs, {len(mats)} mats) ===", flush=True)

    bc = bake_channel_via_emit(bake_obj, mats, res, "Base Color", samples=4, margin=margin)
    rgh = bake_channel_via_emit(bake_obj, mats, res, "Roughness", samples=3, margin=margin)
    met = bake_channel_via_emit(bake_obj, mats, res, "Metallic", samples=3, margin=margin)
    ao = bake_channel_via_emit(bake_obj, mats, res, "AO", samples=6, margin=margin, ao_mode=True)
    nrm = bake_normal_dx(bake_obj, mats, res, samples=4, margin=margin)

    # Remove temp joined mesh
    bpy.data.objects.remove(bake_obj, do_unlink=True)

    orm_f = np.stack([
        np.clip(ao[:, :, 0], 0.0, 1.0),
        np.clip(rgh[:, :, 0], 0.04, 0.98),
        np.clip(met[:, :, 0], 0.0, 1.0),
    ], axis=-1)

    p_bc = os.path.join(OUT_TEX_DIR, f"T_PKM26_{short_name}_BaseColor_{tag}.png")
    p_nrm = os.path.join(OUT_TEX_DIR, f"T_PKM26_{short_name}_NormalDX_{tag}.png")
    p_orm = os.path.join(OUT_TEX_DIR, f"T_PKM26_{short_name}_ORM_{tag}.png")

    save_png_native(bc[:, :, :3], p_bc, is_srgb=True)
    save_png_native(nrm[:, :, :3], p_nrm, is_srgb=False)
    save_png_native(orm_f, p_orm, is_srgb=False)

    dt = time.time() - t0
    print(
        f"BAKED {short_name} ({tag}) in {dt:.1f}s | "
        f"BC mean={bc[:, :, :3].mean()*255:.1f} | NRM_Z mean={nrm[:, :, 2].mean():.3f} | "
        f"AO={orm_f[:,:,0].mean():.2f} RGH={orm_f[:,:,1].mean():.2f} MET={orm_f[:,:,2].mean():.2f}",
        flush=True
    )
    return {
        "res": res,
        "basecolor": os.path.basename(p_bc),
        "normaldx": os.path.basename(p_nrm),
        "orm": os.path.basename(p_orm),
        "seconds": round(dt, 1),
    }


def main():
    bpy.ops.wm.open_mainfile(filepath=MASTER_BLEND)
    setup_cycles_optix()
    with open(STATS_JSON, "r", encoding="utf-8") as f:
        stats = json.load(f)

    only = os.environ.get("PKM_BAKE_ONLY", "").strip()
    receipt_path = os.path.join(MODEL_DIR, "bake_receipt.json")
    receipt = json.load(open(receipt_path, "r", encoding="utf-8")) if (only and os.path.exists(receipt_path)) else {}
    specs = [
        ("Atlas_ReceiverMetal", "ReceiverMetal", 4096),
        ("Atlas_WoodBakelite",  "WoodBakelite",  4096),
        ("Atlas_AmmoBox4BO",    "AmmoBox4BO",    4096),
        ("Atlas_Bipod",         "Bipod",         2048),
    ]
    for atlas_key, short_name, res in specs:
        if only and short_name != only and atlas_key != only:
            continue
        receipt[short_name] = bake_atlas(atlas_key, short_name, res, stats[atlas_key]["objs"])

    with open(receipt_path, "w", encoding="utf-8") as f:
        json.dump(receipt, f, indent=2, ensure_ascii=False)
    print("ALL_4_PKM_PBR_ATLASES_BAKED", flush=True)


if __name__ == "__main__":
    main()
