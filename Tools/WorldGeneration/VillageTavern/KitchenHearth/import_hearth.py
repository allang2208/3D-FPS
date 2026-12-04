"""Save two hollow-flue hearths with explicit non-obstructing collision and hero
split-oak firewood / radial end-grain / burning charred wood-brand PBR finishes."""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

here = Path(__file__).resolve().parent
out = here.parents[3] / "SourceAssets/HillsVillageTavern/KitchenHearth"
tex_dir = out / "Textures"
stage = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
dest = "/Game/WorldGeneration/VillageTavern/KitchenHearth"
api = u.AssetToolsHelpers.get_asset_tools()
edit = u.MaterialEditingLibrary
sm = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
saved: list[str] = []


def save(obj):
    if not u.EditorAssetLibrary.save_loaded_asset(obj, False):
        raise RuntimeError("Failed to save " + obj.get_path_name())
    saved.append(obj.get_name())


inputs = json.loads((here / "surfaces.json").read_text())
surfaces = {}
for key, path in inputs.items():
    if key.startswith("Quixel"):
        continue
    obj = u.load_asset(path)
    if not obj:
        raise RuntimeError("Missing surface dependency " + path)
    surfaces[key] = obj

imported_tex_cache: dict[str, object] = {}


def import_tex(filename: str, kind: str, max_size: int = 1024):
    if filename in imported_tex_cache:
        return imported_tex_cache[filename]
    src = tex_dir / filename
    if not src.exists():
        raise RuntimeError(f"Missing hearth texture: {src}")
    tname = src.stem
    task = u.AssetImportTask()
    task.filename = str(src)
    task.destination_path = dest
    task.destination_name = tname
    task.automated = True
    task.replace_existing = True
    task.factory = u.TextureFactory()
    api.import_asset_tasks([task])
    objs = task.get_objects()
    tex = objs[0] if objs else u.load_asset(f"{dest}/{tname}")
    if not tex:
        raise RuntimeError(f"Failed texture import: {src}")
    normal = kind == "N"
    color = kind in ("BC", "E")
    tex.modify()
    tex.srgb = kind == "BC"
    tex.compression_settings = (
        u.TextureCompressionSettings.TC_NORMALMAP
        if normal
        else (u.TextureCompressionSettings.TC_DEFAULT if color else u.TextureCompressionSettings.TC_MASKS)
    )
    tex.set_editor_property("max_texture_size", int(max_size))
    tex.set_editor_property("never_stream", False)
    if normal:
        tex.flip_green_channel = False
    save(tex)
    imported_tex_cache[filename] = tex
    return tex


def build_pbr_mat(
    slot_key: str,
    mat_name: str,
    tex_prefix: str,
    spec_val: float = 0.24,
    emissive_boost: tuple[float, float, float] | None = None,
    pulse_ember: bool = False,
):
    material = api.create_asset(mat_name, dest, u.Material, u.MaterialFactoryNew())
    material.set_editor_property("used_with_instanced_static_meshes", True)
    edit.delete_all_material_expressions(material)

    def node(kind, x, y):
        return edit.create_material_expression(material, getattr(u, "MaterialExpression" + kind), x, y)

    def wire(a, out_pin, b, in_pin):
        if not edit.connect_material_expressions(a, out_pin, b, in_pin):
            raise RuntimeError(f"Failed to connect {mat_name}: {out_pin} -> {in_pin}")

    def out_mp(a, pin, mp_name):
        if not edit.connect_material_property(a, pin, getattr(u.MaterialProperty, "MP_" + mp_name)):
            raise RuntimeError(f"Failed to connect {mat_name} MP_{mp_name}")

    t_bc = import_tex(f"{tex_prefix}_BC.png", "BC", 1024)
    t_n = import_tex(f"{tex_prefix}_N.png", "N", 1024)
    t_orm = import_tex(f"{tex_prefix}_ORM.png", "ORM", 1024)

    s_bc = node("TextureSample", -620, -200)
    s_bc.texture = t_bc
    s_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR

    s_n = node("TextureSample", -620, 60)
    s_n.texture = t_n
    s_n.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL

    s_orm = node("TextureSample", -620, 320)
    s_orm.texture = t_orm
    s_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS

    out_mp(s_bc, "RGB", "BASE_COLOR")
    out_mp(s_n, "RGB", "NORMAL")
    out_mp(s_orm, "R", "AMBIENT_OCCLUSION")
    out_mp(s_orm, "G", "ROUGHNESS")

    c_spec = node("Constant", -220, 520)
    c_spec.set_editor_property("r", float(spec_val))
    out_mp(c_spec, "", "SPECULAR")

    if emissive_boost is not None:
        t_e = import_tex(f"{tex_prefix}_E.png", "E", 1024)
        s_e = node("TextureSample", -620, 640)
        s_e.texture = t_e
        s_e.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR

        c_col = node("Constant3Vector", -620, 860)
        c_col.constant = u.LinearColor(emissive_boost[0], emissive_boost[1], emissive_boost[2], 1.0)

        em_mul = node("Multiply", -300, 720)
        wire(s_e, "RGB", em_mul, "A")
        wire(c_col, "", em_mul, "B")

        if pulse_ember:
            t_node = node("Time", -760, 1060)
            t_mul = node("Multiply", -600, 1060)
            c_spd = node("Constant", -760, 1140)
            c_spd.set_editor_property("r", 0.36)
            wire(t_node, "", t_mul, "A")
            wire(c_spd, "", t_mul, "B")
            s_node = node("Sine", -440, 1060)
            wire(t_mul, "", s_node, "")
            p_mul = node("Multiply", -300, 1060)
            c_amp = node("Constant", -440, 1140)
            c_amp.set_editor_property("r", 0.14)
            wire(s_node, "", p_mul, "A")
            wire(c_amp, "", p_mul, "B")
            p_add = node("Add", -160, 1060)
            c_one = node("Constant", -300, 1140)
            c_one.set_editor_property("r", 1.0)
            wire(p_mul, "", p_add, "A")
            wire(c_one, "", p_add, "B")
            em_final = node("Multiply", -40, 760)
            wire(em_mul, "", em_final, "A")
            wire(p_add, "", em_final, "B")
            out_mp(em_final, "", "EMISSIVE_COLOR")
        else:
            out_mp(em_mul, "", "EMISSIVE_COLOR")

    edit.recompile_material(material)
    save(material)
    surfaces[slot_key] = material


# Split-oak firewood with ultra-restrained deep char-fissure glow strictly inside the flame core (0 lava web!)
build_pbr_mat(
    "Wood",
    "M_TavernHearthSplitOak",
    "T_Hearth_SplitOak",
    spec_val=0.20,
    emissive_boost=(1.10, 0.22, 0.018),
    pulse_ember=True,
)
# Unlit cold charred split-oak for SM_TavernCookHearthRuined (reuses same 3 textures, 0 emissive!)
build_pbr_mat(
    "WoodCold",
    "M_TavernHearthSplitOakCold",
    "T_Hearth_SplitOak",
    spec_val=0.18,
    emissive_boost=None,
)
# Crisp axe-chopped radial oak end-grain matching adjacent firewood rack
build_pbr_mat(
    "WoodEndgrain",
    "M_TavernHearthEndgrain",
    "T_Hearth_Endgrain",
    spec_val=0.18,
    emissive_boost=None,
)
# Matte blackened charred wood-brand chunks with sparse warm orange ember pockets inside the crib core
build_pbr_mat(
    "WoodBrand",
    "M_TavernHearthWoodBrand",
    "T_Hearth_WoodBrand",
    spec_val=0.20,
    emissive_boost=(1.65, 0.34, 0.025),
    pulse_ember=True,
)


def box(bounds):
    xa, xb, ya, yb, za, zb = bounds
    b = u.KBoxElem()
    b.set_editor_property("center", u.Vector((xa + xb) / 2, (ya + yb) / 2, (za + zb) / 2))
    for prop, span in zip(("x", "y", "z"), (xb - xa, yb - ya, zb - za)):
        b.set_editor_property(prop, span)
    return b


for name in ("SM_TavernCookHearth", "SM_TavernCookHearthRuined"):
    task = u.AssetImportTask()
    task.filename = str(out / (name + ".fbx"))
    task.destination_path = dest
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.factory = u.FbxFactory()
    opt = u.FbxImportUI()
    opt.automated_import_should_detect_type = False
    opt.import_mesh = True
    opt.import_as_skeletal = False
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opt.import_materials = False
    opt.import_textures = False
    data = opt.static_mesh_import_data
    data.combine_meshes = True
    data.convert_scene = True
    data.convert_scene_unit = True
    data.transform_vertex_to_absolute = True
    data.import_mesh_lods = True
    data.auto_generate_collision = False
    data.generate_lightmap_u_vs = True
    data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opt
    api.import_asset_tasks([task])
    mesh = u.load_asset(dest + "/" + name)
    if not mesh:
        raise RuntimeError("Cook hearth import failed " + name)
    for i, slot in enumerate(mesh.static_materials):
        sname = str(slot.material_slot_name)
        if sname not in surfaces:
            raise RuntimeError(f"Unmapped hearth material slot: {sname}")
        mesh.set_material(i, surfaces[sname])
    sm.set_lod_screen_sizes(mesh, [1.0, 0.23, 0.075])
    body = mesh.get_editor_property("body_setup")
    agg = body.get_editor_property("agg_geom")
    solids = [
        (0.1, 104.5, -72.6, 72.6, 0, 9.8), (0.2, 84.3, -71, 71, 9.8, 26.3),
        (0.6, 13, -52, 52, 26.3, 140.9),
        (0.6, 76.3, -69.6, -52, 26.3, 140.9), (0.6, 76.3, 52, 69.6, 26.3, 140.9),
        (0.6, 84.5, -71, -64.6, 140.9, 151), (0.6, 84.5, 64.6, 71, 140.9, 151),
        (78, 84.5, -64.6, 64.6, 140.9, 151),
    ]
    for z1, z2, x1, x2, w, g in [
        (151, 177, 3, 73, 55, 6), (177, 205, 7, 62, 36, 6),
        (205, 229, 13, 55, 22, 6), (229, 665, 13, 55, 21.6, 6.2),
    ]:
        solids.extend(
            [
                (x1, x1 + g, -w, w, z1, z2), (x2 - g, x2, -w, w, z1, z2),
                (x1 + g, x2 - g, -w, -w + g, z1, z2), (x1 + g, x2 - g, w - g, w, z1, z2),
            ]
        )
    agg.set_editor_property("box_elems", [box(b) for b in solids])
    agg.set_editor_property("convex_elems", [])
    body.set_editor_property("agg_geom", agg)
    body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AND_COMPLEX)
    save(mesh)

(stage / "saved.json").write_text(json.dumps(saved, indent=2))
u.log("TAVERN_COOK_HEARTH_SAVED " + json.dumps({"count": len(saved), "assets": saved}))
