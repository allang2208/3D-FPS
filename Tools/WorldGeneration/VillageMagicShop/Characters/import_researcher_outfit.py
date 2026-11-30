"""Import & bake dedicated WitchHut Field Researcher Scholar Outfit (SK_Researcher_Outfit + 4 calibrated 1K BC maps + 3 LODs)
into /Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Outfit/ in headless UE 5.8.
"""
import gzip
import json
from pathlib import Path

import unreal as ue

OUTFIT_DIR = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/WitchHutOutpost/ResearcherOutfitR1")
TEX_DIR = OUTFIT_DIR / "Textures"
RECEIPT_PATH = OUTFIT_DIR / "outfit-saved.json"

DEST = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Outfit"
SMITH = "/Game/Characters/VillageBlacksmithNPC20261118"
SMITH_MATS = f"{SMITH}/BodyOutfit/Materials"
SMITH_SURF = f"{SMITH}/BodyOutfit/SurfaceR2"

ASSETS = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
MAT_LIB = ue.MaterialEditingLibrary
PROPS = ue.MaterialProperty
GEO = ue.GeometryScript_AssetUtils
BONES = ue.GeometryScript_BoneWeights
MAT_API = ue.GeometryScript_Materials
LIST_API = ue.GeometryScript_List
SKEL_ED = ue.get_editor_subsystem(ue.SkeletalMeshEditorSubsystem)

saved_packages = []


def require(path: str):
    obj = ue.load_asset(path)
    if obj is None:
        raise RuntimeError("Missing required UE asset: " + path)
    return obj


def save(obj):
    pkg = obj.get_path_name().split(".")[0]
    if not pkg.startswith(DEST + "/") or not ASSETS.save_loaded_asset(obj, False):
        raise RuntimeError("Failed saving Researcher package: " + pkg)
    saved_packages.append(pkg)
    return obj


def import_bc_texture(slot: str):
    name = f"T_Researcher_{slot}_BC"
    src = TEX_DIR / f"{name}.png"
    if not src.is_file():
        raise RuntimeError(f"Missing graded Researcher texture: {src}")
    dest_path = f"{DEST}/Textures"
    ASSETS.make_directory(dest_path)
    task = ue.AssetImportTask()
    task.filename = str(src)
    task.destination_path = dest_path
    task.destination_name = name
    task.factory = ue.TextureFactory()
    task.replace_existing = True
    task.replace_existing_settings = True
    task.automated = True
    task.save = False
    TOOLS.import_asset_tasks([task])
    tex = ue.load_asset(f"{dest_path}/{name}")
    if not tex:
        raise RuntimeError("Failed importing texture " + name)
    tex.set_editor_property("srgb", True)
    tex.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_DEFAULT)
    tex.set_editor_property("lod_group", ue.TextureGroup.TEXTUREGROUP_CHARACTER)
    tex.set_editor_property("max_texture_size", 1024)
    return save(tex)


def build_researcher_material(slot: str, is_cloth: bool, specular: float, fuzz: float = 0.0):
    folder = f"{DEST}/Materials"
    ASSETS.make_directory(folder)
    name = f"M_Researcher_{slot}"
    pkg = f"{folder}/{name}"
    mat = ue.load_asset(pkg) if ASSETS.does_asset_exist(pkg) else TOOLS.create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())
    MAT_LIB.delete_all_material_expressions(mat)
    mat.set_editor_property("two_sided", is_cloth)
    mat.set_editor_property("use_material_attributes", is_cloth)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_CLOTH if is_cloth else ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    MAT_LIB.set_material_usage(mat, ue.MaterialUsage.MATUSAGE_SKELETAL_MESH)

    bc_tex = import_bc_texture(slot)
    n_tex = require(f"{SMITH_SURF}/T_Smith_{slot}_N")
    orm_tex = require(f"{SMITH_SURF}/T_Smith_{slot}_ORM")

    def make_node(cls, **kwargs):
        n = MAT_LIB.create_material_expression(mat, cls)
        for k, v in kwargs.items():
            n.set_editor_property(k, v)
        return n

    bc = make_node(ue.MaterialExpressionTextureSample, texture=bc_tex, sampler_type=ue.MaterialSamplerType.SAMPLERTYPE_COLOR)
    norm = make_node(ue.MaterialExpressionTextureSample, texture=n_tex, sampler_type=ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    orm = make_node(ue.MaterialExpressionTextureSample, texture=orm_tex, sampler_type=ue.MaterialSamplerType.SAMPLERTYPE_MASKS)
    spec = make_node(ue.MaterialExpressionConstant, r=specular)

    if is_cloth:
        attrs = make_node(ue.MaterialExpressionMakeMaterialAttributes)
        MAT_LIB.connect_material_expressions(bc, "RGB", attrs, "BaseColor")
        MAT_LIB.connect_material_expressions(orm, "R", attrs, "AmbientOcclusion")
        MAT_LIB.connect_material_expressions(orm, "G", attrs, "Roughness")
        MAT_LIB.connect_material_expressions(orm, "B", attrs, "Metallic")
        MAT_LIB.connect_material_expressions(spec, "", attrs, "Specular")
        MAT_LIB.connect_material_expressions(norm, "RGB", attrs, "Normal")
        mul = make_node(ue.MaterialExpressionMultiply)
        sc_fuzz = make_node(ue.MaterialExpressionConstant, r=0.38)
        MAT_LIB.connect_material_expressions(bc, "RGB", mul, "A")
        MAT_LIB.connect_material_expressions(sc_fuzz, "", mul, "B")
        MAT_LIB.connect_material_expressions(mul, "", attrs, "SubsurfaceColor")
        fuzz_c = make_node(ue.MaterialExpressionConstant, r=fuzz)
        MAT_LIB.connect_material_expressions(fuzz_c, "", attrs, "ClearCoat")
        MAT_LIB.connect_material_property(attrs, "", PROPS.MP_MATERIAL_ATTRIBUTES)
    else:
        MAT_LIB.connect_material_property(bc, "RGB", PROPS.MP_BASE_COLOR)
        MAT_LIB.connect_material_property(orm, "R", PROPS.MP_AMBIENT_OCCLUSION)
        MAT_LIB.connect_material_property(orm, "G", PROPS.MP_ROUGHNESS)
        MAT_LIB.connect_material_property(orm, "B", PROPS.MP_METALLIC)
        MAT_LIB.connect_material_property(spec, "", PROPS.MP_SPECULAR)
        MAT_LIB.connect_material_property(norm, "RGB", PROPS.MP_NORMAL)

    MAT_LIB.recompile_material(mat)
    return save(mat)


def main():
    ASSETS.make_directory(DEST)
    body = require(f"{SMITH}/SK_Smith_Body")

    slot_materials = {
        "Linen":  build_researcher_material("Linen",  True,  0.26, fuzz=0.16),
        "Twill":  build_researcher_material("Twill",  True,  0.25, fuzz=0.09),
        "Apron":  build_researcher_material("Apron",  False, 0.34),
        "Saddle": build_researcher_material("Saddle", False, 0.36),
        "Boot":   require(f"{SMITH_MATS}/M_Smith_Boot"),
        "Sole":   require(f"{SMITH_MATS}/M_Smith_Sole"),
        "Brass":  require(f"{SMITH_MATS}/M_Smith_Brass"),
        "Thread": require(f"{SMITH_MATS}/M_Smith_Thread"),
    }

    with gzip.open(OUTFIT_DIR / "researcher_outfit_r1.json.gz", "rt", encoding="utf-8") as fh:
        data = json.load(fh)

    ref_dm, ref_res = GEO.copy_mesh_from_skeletal_mesh(
        body, ue.DynamicMesh(), ue.GeometryScriptCopyMeshFromAssetOptions(), ue.GeometryScriptMeshReadLOD(lod_index=0)
    )
    if ref_res != ue.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError("Failed reading SK_Smith_Body reference bones")

    points, normals, uvs, weights, faces = [], [], [], [], []
    index_map = {}
    for i, tri in enumerate(data["triangles"]):
        out_face = []
        for j, v in enumerate(tri):
            uv = data["uv"][i][j]
            n = data["normals"][i][j]
            key = (v, round(uv[0], 5), round(uv[1], 5), round(n[0], 5), round(n[1], 5), round(n[2], 5))
            if key not in index_map:
                index_map[key] = len(points)
                points.append(ue.Vector(*data["positions"][v]))
                normals.append(ue.Vector(*n))
                uvs.append(ue.Vector2D(*uv))
                weights.append(data["weights"][v])
            out_face.append(index_map[key])
        faces.append(ue.IntVector(*out_face))

    dm = ue.DynamicMesh()
    buffers = ue.GeometryScriptSimpleMeshBuffers(vertices=points, normals=normals, uv0=uvs, triangles=faces)
    ue.GeometryScript_MeshEdits.append_buffers_to_mesh(dm, buffers, 0, True)
    BONES.copy_bones_from_mesh(ref_dm, dm)
    BONES.mesh_create_bone_weights(dm)
    for i, row in enumerate(weights):
        BONES.set_vertex_bone_weights(
            dm, i, [ue.GeometryScriptBoneWeight(bone_index=int(b), weight=float(w)) for b, w in row if w > 0.0]
        )

    set_all_mats = next(
        getattr(MAT_API, n) for n in dir(MAT_API) if n.lower().replace("_", "") == "setalltrianglematerialids"
    )
    set_all_mats(dm, LIST_API.convert_array_to_index_list(data["triangle_materials"], ue.GeometryScriptIndexType.MATERIAL_ID), True)

    ordered_mats = {slot: slot_materials[slot] for slot in data["material_slots"]}
    asset_path = f"{DEST}/SK_Researcher_Outfit"
    if ASSETS.does_asset_exist(asset_path):
        ASSETS.delete_asset(asset_path)

    opts = ue.GeometryScriptCreateNewSkeletalMeshAssetOptions(
        use_mesh_bone_proportions=True,
        enable_recompute_normals=False,
        enable_recompute_tangents=True,
        materials=ordered_mats,
    )
    mesh, res = ue.GeometryScript_NewAssetUtils.create_new_skeletal_mesh_asset_from_mesh(
        dm, body.skeleton, asset_path, opts
    )
    if res != ue.GeometryScriptOutcomePins.SUCCESS or not mesh:
        raise RuntimeError("Failed creating SK_Researcher_Outfit")

    if not SKEL_ED.regenerate_lod(mesh, 3, True, False):
        raise RuntimeError("Failed regenerating 3 LODs on SK_Researcher_Outfit")

    save(mesh)
    lods = int(SKEL_ED.get_lod_count(mesh))
    receipt = {
        "batch": "ResearcherOutfitR1",
        "mesh": mesh.get_path_name(),
        "skeleton": mesh.skeleton.get_path_name(),
        "verts": len(points),
        "tris": len(faces),
        "lods": lods,
        "slots": data["material_slots"],
        "packages": saved_packages,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    ue.log(f"[ResearcherOutfitR1] Saved SK_Researcher_Outfit: verts={len(points)}, tris={len(faces)}, lods={lods}, pkgs={len(saved_packages)}")


if __name__ == "__main__":
    main()
