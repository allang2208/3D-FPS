"""Bake the Watcher-only projected wave material. Does not edit the shared brute or laser assets."""
from pathlib import Path
import json
import os
import sys
import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Build"))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__)

DEST = "/Game/Monsters/ChainWatcher/VFX"
NAME = "M_ChainWatcher_GroundWave"
ART = Path(os.environ.get("FPSGAME_ART_PRODUCTION", "F:/FPSGAMEData/ArtProduction"))
OUT = ART / "ChainWatcher/GroundWaveV5"
OUT.mkdir(exist_ok=True, parents=True)
mel = u.MaterialEditingLibrary
lib = u.EditorAssetLibrary
lib.make_directory(DEST)
mat = lib.load_asset(DEST + "/" + NAME) if lib.does_asset_exist(DEST + "/" + NAME) else None
if mat:
    mel.delete_all_material_expressions(mat)
else:
    mat = u.AssetToolsHelpers.get_asset_tools().create_asset(NAME, DEST, u.Material, u.MaterialFactoryNew())
mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
mat.set_editor_property("two_sided", True)
uv = mel.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -700, 0)
tex = mel.create_material_expression(mat, u.MaterialExpressionTextureObject, -700, 160)
tex.set_editor_property("texture", u.load_asset("/Game/Monsters/SupportBeamBrute/VFX/Textures/T_SupportBeam_SlamWave"))
tex.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)


def scalar(name, default, y):
    p = mel.create_material_expression(mat, u.MaterialExpressionScalarParameter, -700, y)
    p.set_editor_property("parameter_name", name)
    p.set_editor_property("default_value", default)
    return p


node = mel.create_material_expression(mat, u.MaterialExpressionCustom, -265, 0)
node.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
node.set_editor_property("description", "Watcher projected dual ripple and violet crest")
node.set_editor_property("code", r"""
// UV is signed XY in units of the gameplay radius. Expansion changes the
// sampling frequency only. No interpolated heights or displacement in the shader.
float2 p = UV * max(RadiusCm, 1.0);
float r = length(p);
float t = saturate(Age / .58);
float t2 = saturate((Age - .085) / .55);
float tc = saturate(Age / .56);
float a = lerp(38.0, RadiusCm * 1.12, 1.0 - pow(1.0-t, 2.35));
float b = lerp(28.0, RadiusCm * .80, 1.0 - pow(1.0-t2, 2.2));
float c = lerp(42.0, RadiusCm * 1.04, 1.0 - pow(1.0-tc, 2.4));
float2 q = float2(.788011*p.x + .615661*p.y, -.615661*p.x + .788011*p.y);
float w = Texture2DSample(Wave, WaveSampler, saturate(.5 + .5*p/a)).r * step(r,a);
float w2 = Texture2DSample(Wave, WaveSampler, saturate(.5 + .5*q/b)).r * step(r,b);
float3 inner = lerp(float3(.36,.05,.88), float3(1.65,.44,2.75), w);
float3 trail = lerp(float3(.24,.03,.66), float3(1.22,.24,2.40), w2);
float3 col = inner*w*lerp(2.45,.95,t)*.96*(1.0-smoothstep(.18,1.0,t));
col += trail*w2*lerp(1.95,.72,t2)*.86*saturate((Age-.085)/.04)*(1.0-smoothstep(.15,1.0,t2));
float v = saturate((r/c-.12)/.88);
float theta = atan2(p.y, p.x + .0001) - Age*.837758;
float f = .62+.38*sin(theta*6.0+Age*6.5-v*9.0)*cos(theta*3.0-Age*4.2+v*6.0);
float band = pow(saturate(sin(v*3.14159265)),1.85);
float3 crest = lerp(float3(1.45,.10,.32),float3(.68,.26,1.35),saturate(v*.75+tc*.45));
crest = lerp(crest,float3(1.60,.82,.96),band*band*.65);
return col + crest * band * f * (.80+.2*sin(Age*14.0)) * (1.0-pow(tc,1.55)) * 1.65;
""")
inputs = {"UV": uv, "Wave": tex, "Age": scalar("WaveAge", 0, 360), "RadiusCm": scalar("RadiusCm", 460, 490)}
pins = []
for name in inputs:
    pin = u.CustomInput()
    pin.set_editor_property("input_name", name)
    pins.append(pin)
node.set_editor_property("inputs", pins)
for name, value in inputs.items():
    if not mel.connect_material_expressions(value, "", node, name):
        raise RuntimeError(name)
mel.connect_material_property(node, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
mel.recompile_material(mat)
if not lib.save_loaded_asset(mat, False):
    raise RuntimeError(NAME)
(OUT / "import.json").write_text(json.dumps(dict(batch=os.environ["FPSGAME_QUEUE_BATCH"],
    saved=mat.get_path_name(), runtime_tested=False), indent=2), encoding="utf-8")
