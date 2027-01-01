"""Author the death plume only. The V15 gun material and atlas stay read-only."""
import json
import os
from pathlib import Path
import sys
import unreal as u

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Tools/Build"))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__)

ART = Path(os.environ.get("FPSGAME_ART_PRODUCTION", "F:/FPSGAMEData/ArtProduction"))
FEATURE = Path("RootseerLord/VioletMist_20261230")
SRC = Path(os.environ.get("FPSGAME_MONSTER_SOURCE", ART / "SourceAssets/Monsters")) / FEATURE
OUT = ART / FEATURE
SAMPLE = ROOT / "SourceAssets/MuzzleSmokeV1520260923/SmokeDensity.hlsl"
TARGET = "/Game/Monsters/RootseerLord/Materials/M_RootseerLord_SporeCloudVFX"
ATLAS = "/Game/Weapons/GunplayFX/T_MuzzleSmokeMantaflowV14"
TAG = "RootseerSporeCloudVFX"
MEL = u.MaterialEditingLibrary


def shader():
    # Inline the actual V15 sampler in separate scopes. Keep the UE Custom
    # node's texture/sampler pair, with no Niagara-only particle inputs.
    density = SAMPLE.read_text(encoding="utf-8-sig").strip()
    body, sep, value = density.rpartition("return ")
    if not sep or not value.endswith(";") or "SmokeAtlasSampler" not in body:
        raise RuntimeError("The shared V15 flipbook interface has changed")
    layers = []
    for layer in ("bank", "veil", "curl"):
        layers.append(f"""float {layer};
{{
    float2 SpriteUV = {layer}UV;
    float ParticleAge = {layer}Age;
    {body}
    {layer} = {value}
}}""")
    template = (SRC / "DeathVioletMist.hlsl").read_text(encoding="utf-8-sig")
    return template.replace("// @V15_DENSITY@", "\n".join(layers))


def connect(src, dst, name):
    if not MEL.connect_material_expressions(src, "", dst, name):
        raise RuntimeError("Cannot connect " + name + " on " + dst.get_name())


def install(mat, cloud, alpha):
    """Used both by the original full importer and by the targeted update."""
    if mat.get_path_name().split(".")[0] != TARGET or cloud.get_editor_property("description") != TAG:
        raise RuntimeError("Not the Rootseer death mist")
    atlas = u.EditorAssetLibrary.load_asset(ATLAS)
    if not atlas:
        raise RuntimeError("Missing V15 smoke atlas")
    pins = list(cloud.get_editor_property("inputs"))
    names = [str(pin.get_editor_property("input_name")) for pin in pins]
    # Configure the texture before exposing a new required input. A live
    # change notification between those steps compiles an incomplete graph.
    textures = [n for n in MEL.get_inputs_for_material_expression(mat, cloud)
                if isinstance(n, u.MaterialExpressionTextureObject)
                and n.get_editor_property("texture") == atlas]
    tex = textures[0] if textures else MEL.create_material_expression(
        mat, u.MaterialExpressionTextureObject, -865, 640)
    tex.set_editor_property("texture", atlas)
    tex.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    if "SmokeAtlas" not in names:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", "SmokeAtlas")
        pins.append(pin)
        cloud.set_editor_property("inputs", pins, u.PropertyAccessChangeNotifyMode.NEVER)
    connect(tex, cloud, "SmokeAtlas")
    cloud.set_editor_property("code", shader())
    if isinstance(alpha, u.MaterialExpressionComponentMask):
        fade = MEL.create_material_expression(mat, u.MaterialExpressionDepthFade, 210, 160)
        connect(alpha, fade, str(MEL.get_material_expression_input_names(fade)[0]))
        if not MEL.connect_material_property(fade, "", u.MaterialProperty.MP_OPACITY):
            raise RuntimeError("Could not attach the soft intersection")
    elif isinstance(alpha, u.MaterialExpressionDepthFade):
        fade = alpha
    else:
        raise RuntimeError("Unknown opacity chain, preserving the current material")
    fade.set_editor_property("fade_distance_default", 16.0)
    u.log("ROOTSEER_MIST compiling complete graph using " + tex.get_path_name())
    errors = MEL.recompile_material(mat)
    if errors:
        raise RuntimeError(str(errors))


def publish():
    lib = u.EditorAssetLibrary
    mat = lib.load_asset(TARGET)
    if not mat:
        raise RuntimeError("Missing original death material")
    rgb = MEL.get_material_property_input_node(mat, u.MaterialProperty.MP_EMISSIVE_COLOR)
    alpha = MEL.get_material_property_input_node(mat, u.MaterialProperty.MP_OPACITY)
    cloud, = [n for n in MEL.get_inputs_for_material_expression(mat, rgb)
              if isinstance(n, u.MaterialExpressionCustom) and n.get_editor_property("description") == TAG]
    install(mat, cloud, alpha)
    if hasattr(u.ForestVillageRegion, "flush_all_shader_compilation"):
        u.ForestVillageRegion.flush_all_shader_compilation()
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError("Save failed for " + TARGET)
    u.log("ROOTSEER_MIST saved " + mat.get_path_name())
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "material.json").write_text(json.dumps(dict(
        batch=os.environ["FPSGAME_QUEUE_BATCH"], saved=mat.get_path_name(),
        atlas=ATLAS, sampler=SAMPLE.relative_to(ROOT).as_posix(), layers=["bank", "veil", "curl"],
        fade_distance_cm=16, clock="Progress", opacity="Opacity", runtime_tested=False),
        indent=2), encoding="utf-8")


if __name__ == "__main__":
    publish()
