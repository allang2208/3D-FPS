"""FPSGAME Apprentice Staff — 4 Upgraded Crowns V8 (100% Pure Original Meshy 4K PBR, Default Lit).

Zero artificial albedo warping, zero ClearCoat plastic overrides, zero color repainting!
Feeds Meshy's untouched 4096x4096 PBR maps directly into standard UE 5.8 MSM_DEFAULT_LIT:
  - BaseColor        <- T_StaffCrownV8_Meshy_BC (100% original sRGB)
  - Metallic         <- T_StaffCrownV8_Meshy_ORM.B (100% original Meshy Metallic)
  - Roughness        <- T_StaffCrownV8_Meshy_ORM.G (100% original Meshy Roughness)
  - AmbientOcclusion <- T_StaffCrownV8_Meshy_ORM.R
  - Normal           <- T_StaffCrownV8_Meshy_N (DirectX -Y normal, strength 1.0)
  - EmissiveColor    <- Restrained BC-native Active-only boost (0.0 when Dormant CPD[4]=0; subtle authentic
                        glow ONLY on Meshy's own painted runes/circuits/lava when Active CPD[4]=1 + Charge CPD[3]).
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

BASE = "/Game/Weapons/ApprenticeStaff20260927"
UPG = BASE + "/Upgrade20261204"
TEX_V8 = UPG + "/TexturesV8"
MAT_CROWN = BASE + "/CrownRefinement20261009/Materials"
MESH_DST = BASE + "/Meshes"

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaffHeadRedesign20261206\ExportV8MeshyCrowns")
TEX_SRC = SRC_ROOT / "Textures"
FBX_DIR = SRC_ROOT / "Meshes"
RECEIPT_PATH = Path(r"F:\FPSGAMEData\ArtProduction\ApprenticeStaff\HeadRedesign20261206\host_import_v8_meshy_crowns_receipt.json")

EAL = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
MEL = u.MaterialEditingLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
SAVED: list[str] = []


def save_asset(asset):
    pkg = asset.get_outer().get_name()
    if not EAL.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving {pkg}")
    SAVED.append(pkg)


class MatGraph:
    def __init__(self, path: str):
        self.path = path
        if EAL.does_asset_exist(path):
            self.mat = u.load_asset(path)
        else:
            pkg_dir, name = path.rsplit("/", 1)
            self.mat = AT.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
        MEL.delete_all_material_expressions(self.mat)
        self.mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
        self.mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
        self.mat.set_editor_property("use_material_attributes", False)
        self.mat.set_editor_property("two_sided", False)
        self._x = -900
        self._y = -400

    def node(self, cls, **props):
        n = MEL.create_material_expression(self.mat, cls, self._x, self._y)
        self._y += 170
        if self._y > 600:
            self._y = -400
            self._x += 280
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def scalar(self, val: float, name: str | None = None, cpd_index: int | None = None):
        if name:
            n = self.node(u.MaterialExpressionScalarParameter, parameter_name=name, default_value=float(val))
            if cpd_index is not None:
                n.set_editor_property("use_custom_primitive_data", True)
                n.set_editor_property("primitive_data_index", int(cpd_index))
            return n
        return self.node(u.MaterialExpressionConstant, r=float(val))

    def wire(self, src, dst, pin: str, out_ch: str = ""):
        if out_ch == "RGB" and isinstance(src, u.MaterialExpressionVertexColor):
            out_ch = ""
        if not MEL.connect_material_expressions(src, out_ch, dst, pin):
            raise RuntimeError(f"Wire failed in {self.path}: {src}({out_ch}) -> {dst}({pin})")

    def out(self, src, prop, out_ch: str = ""):
        if out_ch == "RGB" and isinstance(src, u.MaterialExpressionVertexColor):
            out_ch = ""
        if not MEL.connect_material_property(src, out_ch, prop):
            raise RuntimeError(f"Output wire failed in {self.path}: {src}({out_ch}) -> {prop}")

    def tex(self, asset, sampler_type, uv=None):
        n = self.node(u.MaterialExpressionTextureSample, texture=asset, sampler_type=sampler_type)
        if uv is not None:
            self.wire(uv, n, "UVs")
        return n

    def custom(self, desc: str, code: str, inputs: dict, width: int = 3):
        n = self.node(u.MaterialExpressionCustom)
        n.set_editor_property("description", desc)
        n.set_editor_property("code", code)
        otype = {
            1: u.CustomMaterialOutputType.CMOT_FLOAT1,
            2: u.CustomMaterialOutputType.CMOT_FLOAT2,
            3: u.CustomMaterialOutputType.CMOT_FLOAT3,
        }[width]
        n.set_editor_property("output_type", otype)
        arr = []
        for pname in inputs:
            ci = u.CustomInput()
            ci.set_editor_property("input_name", pname)
            arr.append(ci)
        n.set_editor_property("inputs", arr)
        for pname, src in inputs.items():
            if isinstance(src, tuple):
                self.wire(src[0], n, pname, src[1])
            else:
                self.wire(src, n, pname)
        return n

    def finish(self) -> u.Material:
        MEL.layout_material_expressions(self.mat)
        MEL.recompile_material(self.mat)
        save_asset(self.mat)
        print(f"MAT_PURE_V8_SAVED {self.path}", flush=True)
        return self.mat


def import_v8_textures() -> dict[str, u.Texture2D]:
    specs = [
        ("T_StaffCrownV8_Meshy_BC", True, u.TextureCompressionSettings.TC_DEFAULT),
        ("T_StaffCrownV8_Meshy_N", False, u.TextureCompressionSettings.TC_NORMALMAP),
        ("T_StaffCrownV8_Meshy_ORM", False, u.TextureCompressionSettings.TC_MASKS),
    ]
    out = {}
    for name, is_srgb, comp in specs:
        src = TEX_SRC / f"{name}.png"
        if not src.is_file():
            raise FileNotFoundError(f"Missing V8 texture: {src}")
        t = u.AssetImportTask()
        t.set_editor_property("filename", str(src))
        t.set_editor_property("destination_path", TEX_V8)
        t.set_editor_property("destination_name", name)
        t.set_editor_property("automated", True)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("save", False)
        AT.import_asset_tasks([t])
        tex = u.load_asset(f"{TEX_V8}/{name}")
        if not tex:
            raise RuntimeError(f"Failed loading imported texture {TEX_V8}/{name}")
        tex.set_editor_property("srgb", is_srgb)
        tex.set_editor_property("compression_settings", comp)
        tex.set_editor_property("virtual_texture_streaming", False)
        tex.set_editor_property("max_texture_size", 4096)
        save_asset(tex)
        out[name] = tex
        print(f"TEX_V8_IMPORTED {TEX_V8}/{name}", flush=True)
    return out


def build_pure_crown_mat(path: str, texs: dict[str, u.Texture2D], emissive_hlsl: str) -> u.Material:
    """100% pure original Meshy PBR (BC, Metallic, Roughness, Normal untouched!) + restrained BC-native Active emissive."""
    g = MatGraph(path)
    uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
    vc = g.node(u.MaterialExpressionVertexColor)
    active = g.scalar(1.0, "StaffCrownActive", cpd_index=4)
    charge = g.scalar(0.0, "StaffChargeLevel", cpd_index=3)

    bc = g.tex(texs["T_StaffCrownV8_Meshy_BC"], u.MaterialSamplerType.SAMPLERTYPE_COLOR, uv)
    nrm = g.tex(texs["T_StaffCrownV8_Meshy_N"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv)
    orm = g.tex(texs["T_StaffCrownV8_Meshy_ORM"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv)

    # Pure direct wiring of Meshy's original 4K PBR maps!
    g.out(bc, u.MaterialProperty.MP_BASE_COLOR, "RGB")
    g.out(orm, u.MaterialProperty.MP_METALLIC, "B")
    g.out(orm, u.MaterialProperty.MP_ROUGHNESS, "G")
    g.out(orm, u.MaterialProperty.MP_AMBIENT_OCCLUSION, "R")
    g.out(nrm, u.MaterialProperty.MP_NORMAL, "RGB")

    em = g.custom(
        "Subtle BC-native Active-only resonance accent (0.0 when Dormant!)",
        emissive_hlsl,
        {"BC": (bc, "RGB"), "VC": (vc, "RGB"), "Active": active, "Charge": charge},
        3,
    )
    g.out(em, u.MaterialProperty.MP_EMISSIVE_COLOR)
    return g.finish()


def build_v8_crown_materials(texs: dict[str, u.Texture2D]) -> dict[str, u.Material]:
    return {
        "M_StaffCrownV8_Spike": build_pure_crown_mat(
            f"{MAT_CROWN}/M_StaffCrownV8_Spike",
            texs,
            "float3 s = pow(max(BC, 0.0001), 0.4545);"
            "float lum = dot(s, float3(0.299, 0.587, 0.114));"
            "float runeM = (1.0 - smoothstep(0.32, 0.46, VC.r)) * smoothstep(0.46, 0.72, lum);"
            "return BC * float3(0.75, 1.05, 1.25) * runeM * (0.45 + 1.15 * Charge) * saturate(Active);",
        ),
        "M_StaffCrownV8_Current": build_pure_crown_mat(
            f"{MAT_CROWN}/M_StaffCrownV8_Current",
            texs,
            "float3 s = pow(max(BC, 0.0001), 0.4545);"
            "float lum = dot(s, float3(0.299, 0.587, 0.114));"
            "float circM = (1.0 - smoothstep(0.34, 0.52, VC.r)) * smoothstep(0.45, 0.72, lum);"
            "return BC * float3(0.70, 1.05, 1.30) * circM * (0.50 + 1.25 * Charge) * saturate(Active);",
        ),
        "M_StaffCrownV8_Wreath": build_pure_crown_mat(
            f"{MAT_CROWN}/M_StaffCrownV8_Wreath",
            texs,
            "float3 s = pow(max(BC, 0.0001), 0.4545);"
            "float jadeM = smoothstep(0.03, 0.10, s.g - max(s.r, s.b) * 0.96) * smoothstep(0.32, 0.52, s.g);"
            "return BC * jadeM * (0.14 + 0.65 * Charge) * saturate(Active);",
        ),
        "M_StaffCrownV8_Heat": build_pure_crown_mat(
            f"{MAT_CROWN}/M_StaffCrownV8_Heat",
            texs,
            "float3 s = pow(max(BC, 0.0001), 0.4545);"
            "float lavaM = smoothstep(0.16, 0.36, s.r - s.b) * smoothstep(0.30, 0.56, s.r);"
            "return BC * float3(1.25, 0.85, 0.55) * lavaM * (0.95 + 1.60 * Charge) * saturate(Active);",
        ),
    }


def configure_lods(sm: u.StaticMesh, name: str):
    nanite = sm.get_editor_property("nanite_settings")
    nanite.enabled = False
    sm.set_editor_property("nanite_settings", nanite)

    reduction_opts = u.StaticMeshReductionOptions()
    lod_specs = [(1.0, 0.0), (0.55, 0.45), (0.28, 0.18), (0.12, 0.07)]
    red_arr = []
    for pct, screen_sz in lod_specs:
        s = u.StaticMeshReductionSettings()
        s.percent_triangles = pct
        s.screen_size = screen_sz
        red_arr.append(s)
    reduction_opts.reduction_settings = red_arr
    reduction_opts.auto_compute_lod_screen_size = False
    SM_SUB.set_lods(sm, reduction_opts)
    print(f"LODS_APPLIED {name:34s} lods={SM_SUB.get_lod_count(sm)} tris0={sm.get_num_triangles(0)}", flush=True)


def import_v8_crown_meshes(mats: dict[str, u.Material]) -> list[dict]:
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    u.SystemLibrary.execute_console_command(world, "Interchange.FeatureFlags.Import.FBX 0")

    specs = [
        ("SM_Staff_crown_spike_crown",   "M_StaffCrownV8_Spike"),
        ("SM_Staff_crown_current_crown", "M_StaffCrownV8_Current"),
        ("SM_Staff_crown_wreath_crown",  "M_StaffCrownV8_Wreath"),
        ("SM_Staff_crown_heat_crown",    "M_StaffCrownV8_Heat"),
    ]
    results = []
    for mesh_name, mat_key in specs:
        fbx_path = FBX_DIR / f"{mesh_name}.fbx"
        if not fbx_path.is_file():
            raise FileNotFoundError(f"Missing V8 Crown FBX: {fbx_path}")
        dst_pkg = f"{MESH_DST}/{mesh_name}"
        if EAL.does_asset_exist(dst_pkg):
            EAL.delete_asset(dst_pkg)

        opts = u.FbxImportUI()
        opts.import_mesh = True
        opts.import_textures = False
        opts.import_materials = False
        opts.import_as_skeletal = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        sm_data = opts.static_mesh_import_data
        sm_data.combine_meshes = True
        sm_data.auto_generate_collision = False
        sm_data.generate_lightmap_u_vs = True
        sm_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
        sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        sm_data.convert_scene = True
        sm_data.force_front_x_axis = False

        task = u.AssetImportTask()
        task.set_editor_property("filename", str(fbx_path))
        task.set_editor_property("destination_path", MESH_DST)
        task.set_editor_property("destination_name", mesh_name)
        task.set_editor_property("automated", True)
        task.set_editor_property("replace_existing", True)
        task.set_editor_property("save", False)
        task.set_editor_property("options", opts)
        AT.import_asset_tasks([task])

        sm = u.load_asset(dst_pkg)
        if not sm:
            raise RuntimeError(f"Failed importing {dst_pkg}")

        sm.set_material(0, mats[mat_key])
        configure_lods(sm, mesh_name)
        save_asset(sm)

        tris = int(sm.get_num_triangles(0))
        bb = sm.get_bounding_box()
        slot_mats = [s.material_interface.get_name() if s.material_interface else "None" for s in sm.get_editor_property("static_materials")]
        info = {
            "package": dst_pkg,
            "lod0_tris": tris,
            "lods": int(SM_SUB.get_lod_count(sm)),
            "slots": slot_mats,
            "bbox_min": [round(float(bb.min.x), 2), round(float(bb.min.y), 2), round(float(bb.min.z), 2)],
            "bbox_max": [round(float(bb.max.x), 2), round(float(bb.max.y), 2), round(float(bb.max.z), 2)],
        }
        results.append(info)
        print(
            f"MESH_PURE_V8_READY {mesh_name}: tris={tris} lods={info['lods']} "
            f"slots={slot_mats} Z=[{bb.min.z:.2f},{bb.max.z:.2f}]",
            flush=True,
        )
    return results


def main():
    texs = import_v8_textures()
    mats = build_v8_crown_materials(texs)
    meshes = import_v8_crown_meshes(mats)

    receipt = {
        "batch": "ApprenticeStaffCrownsV8_PureMeshy_20261206",
        "saved_packages": SAVED,
        "textures": [f"{TEX_V8}/{k}" for k in texs],
        "materials": [f"{MAT_CROWN}/{k}" for k in mats],
        "meshes": meshes,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"V8_PURE_MESHY_HOST_IMPORT_DONE saved={len(SAVED)} receipt={RECEIPT_PATH}", flush=True)


if __name__ == "__main__":
    main()
