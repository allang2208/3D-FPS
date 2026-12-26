"""Background UE5 import for the two V4 I pressure ring packages."""
from pathlib import Path
import sys
import json
import unreal as ue

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())) /
                       "Tools/Monsters/BelltailSerpent/V4"))
from install_shriek import DATA, ME, LIB, material, node, vector, custom, connect, bind, import_surface

batch = "Motion_V4_I_20261224"
source = DATA / "ArtProduction/SourceAssets/Monsters/BelltailSerpent" / batch / "Ring"
out = DATA / "ArtProduction/BelltailSerpent" / batch
dest = "/Game/Monsters/BelltailSerpent/TailDrum"
mat = material("M_Belltail_DrumRing", dest)
for key, value in dict(blend_mode=ue.BlendMode.BLEND_TRANSLUCENT,
                       shading_model=ue.MaterialShadingModel.MSM_UNLIT,
                       two_sided=True, enable_responsive_aa=True, disable_depth_test=False,
                       translucency_pass=ue.MaterialTranslucencyPass.MTP_BEFORE_DOF).items():
    mat.set_editor_property(key, value)
field = custom(mat, "drum_ring.hlsl", ue.CustomMaterialOutputType.CMOT_FLOAT4, {
    "Ridge": (node(mat, ue.MaterialExpressionTextureCoordinate, -1210, -150), ""),
    "EyeDistance": (node(mat, ue.MaterialExpressionPixelDepth, -1210, 30), ""),
    "Pulse": (vector(mat, "Pulse"), "RGBA")})
rgb = node(mat, ue.MaterialExpressionComponentMask, -610, -90, r=True, g=True, b=True, a=False)
alpha = node(mat, ue.MaterialExpressionComponentMask, -610, 170, r=False, g=False, b=False, a=True)
connect(field, rgb)
connect(field, alpha)
inverse = node(mat, ue.MaterialExpressionEyeAdaptationInverse, -350, -100)
connect(rgb, inverse, "LightValueInput")
bind(inverse, ue.MaterialProperty.MP_EMISSIVE_COLOR)
fade = node(mat, ue.MaterialExpressionDepthFade, -350, 140, fade_distance_default=9.)
connect(alpha, fade)
bind(fade, ue.MaterialProperty.MP_OPACITY)
error = ME.recompile_material(mat)
if error:
    raise RuntimeError(str(error))
mesh = import_surface(mat, dest, "SM_Belltail_DrumRing", source)
for asset in (mat, mesh):
    if not LIB.save_loaded_asset(asset, False):
        raise RuntimeError(asset.get_path_name())
receipt = dict(saved=[obj.get_path_name() for obj in (mat, mesh)],
               triangles=[mesh.get_num_triangles(i) for i in range(3)],
               recompile_requested=True, rendered=False, gameplay_tested=False, multiplayer_tested=False)
(out / "ring.json").write_text(json.dumps(receipt, indent=2), encoding="utf8")
ue.log("BELLTAIL_DRUM_SAVED " + json.dumps(receipt))
